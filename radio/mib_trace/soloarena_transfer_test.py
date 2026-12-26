# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contrasta en PC las fuentes de SOLOARENA, la transferencia en RAM y SO1.

El turbo y los analizadores de contenido son dobles de prueba controlados.
Las dos rondas Y1 y SO1, la transferencia primaria, las sumas y las mascaras
proceden de las fuentes generadas. No se abre el puerto ni se lee la placa.
"""
import base64
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch
import zlib

import make_soloarena as build
import soloarena_wire
import span_wire


HERE = Path(__file__).resolve().parent


def check(condition, message):
    """Mantener las verificaciones tambien al ejecutar Python con optimizacion."""
    if not condition:
        raise ValueError(message)


def section(text, start, stop):
    """Extraer secciones completas y fallar si el comienzo resulta ambiguo."""
    check(text.count(start) == 1, 'Inicio ausente o repetido ' + start)
    pos = text.index(start)
    return text[pos:text.index(stop, pos + len(start))]


def reject(paths, targets):
    """Comprobar que un rechazo deja tanto las fuentes como los destinos intactos."""
    before = {f: f.read_bytes() for f in targets}
    try:
        build.stage(paths)
    except ValueError:
        check(all(f.read_bytes() == data for f, data in before.items()), 'Escritura en rechazo')
        return 1
    raise ValueError('El generador acepto una entrada invalida')


def invalid_cases(paths, folder):
    """Probar alias reales, cambios de bytes, huellas y anclas ausentes o duplicadas."""
    a, b, c, d = paths
    count = 0
    for case in ([], paths[:3], paths + [c], [b, a, c, d], [a, b, a, d], [a, b, c, b],
                 [a, b, c, c], [a, b, c, folder], [a, b, c, folder / 'missing' / 'x']):
        count += reject(case, paths)
    for index, source in enumerate(paths):
        alias = folder / f'alias-{index}'
        os.link(source, alias)
        case = paths.copy()
        case[3 if index != 3 else 2] = alias
        count += reject(case, paths)
    for source in (a, b):
        original = source.read_bytes()
        source.write_bytes(original + b' ')
        count += reject(paths, paths)
        source.write_bytes(original)
    for name in ('DUAL_SHA256', 'DUAL_DL_SHA256', 'SOLO_SHA256', 'SOLO_DL_SHA256',
                 'SOLOARENA_SHA256', 'SOLOARENA_DL_SHA256'):
        with patch.object(build, name, '0' * 64):
            count += reject(paths, paths)
    fragment = build.fragment
    for name in ('soloarena_types.inc', 'soloarena_pair.inc', 'soloarena_primary.inc',
                 'soloarena_phy.inc', 'soloarena_wire.inc', 'solo_pair.inc', 'solo_phy.inc',
                 'solo_wire.inc'):
        def changed(part):
            return fragment(part) + (' ' if part == name else '')

        with patch.object(build, 'fragment', changed):
            count += reject(paths, paths)

    original_once = build.once
    for target in range(5):
        for copies in (0, 2):
            position = 0

            def mutate_once(source, anchor, replacement):
                nonlocal position
                if position == target:
                    source = source.replace(anchor, anchor * copies)
                position += 1
                return original_once(source, anchor, replacement)

            with patch.object(build, 'once', mutate_once):
                count += reject(paths, paths)
    return count


def sources(root, folder):
    """Comparar contra SOLO y extraer las funciones exactas compiladas por la prueba."""
    paths = [folder / name for name in ('dual.c', 'dual-dl.c', 'app_main.c', 'dl_rar.c')]
    a, b, c, d = paths
    for path in (a, b):
        path.write_bytes((root / path.name).read_bytes())
    for opts in ([], ['-O']):
        subprocess.run([sys.executable, '-B', *opts, HERE / 'make_soloarena.py', *paths],
                       cwd=folder, check=True)
        for path, digest in ((c, build.SOLOARENA_SHA256), (d, build.SOLOARENA_DL_SHA256)):
            raw = path.read_bytes()
            check(sha256(raw).hexdigest() == digest, 'Huella de salida distinta')
            check(b'\n' not in raw.replace(b'\r\n', b''), 'Finales de linea incorrectos')
            staged = root / 'soloarena' / path.name
            if staged.exists():
                check(raw == staged.read_bytes(), 'Copia distinta en ' + path.name)
    app, dl = (p.read_text(encoding='utf8') for p in (c, d))
    prev_app = build.source(root / 'solo' / c.name, build.SOLO_SHA256)
    prev_dl = build.source(root / 'solo' / d.name, build.SOLO_DL_SHA256)
    part = build.fragment
    original = build.once(app, part('soloarena_types.inc') + '\n' + part('soloarena_pair.inc'),
                          part('solo_pair.inc'))
    original = build.once(original, part('soloarena_wire.inc'), part('solo_wire.inc'))
    check(original == prev_app, 'Cambios en la aplicacion fuera del alcance')
    old = section(prev_dl, '\tsrsran_tdec_t *tdec = control && control->decoder',
                  '    int result = tdec ?')
    original = build.once(dl, part('soloarena_types.inc') + '\n', '')
    original = build.once(original, part('soloarena_primary.inc'), old)
    original = build.once(original, part('soloarena_phy.inc'), part('solo_phy.inc'))
    check(original == prev_dl, 'Cambios en el PHY fuera del alcance')
    check(dl.count('aligned_alloc(') == prev_dl.count('aligned_alloc('),
          'Cambio el numero de reservas del sistema')
    program = section(app, 'static void discard(void *data', '/* SPDX-License-Identifier')
    program += section(app, 'enum { PHASE_BLOCK = 8,', '/* Freeze the estimate')
    program += section(app, '/* SPAN conserva los 80', '/* Solo al final del barrido.')
    primary = section(dl, '    /* Registrar la procedencia',
                      '    if (smt && !quality->invalid && measured_b && result >= 0)')
    (folder / 'transfer_app.inc').write_text(program, encoding='utf8')
    (folder / 'transfer_primary.inc').write_text(primary, encoding='utf8')
    (folder / 'test.c').write_bytes((HERE / 'soloarena_test_transfer.inc').read_bytes())
    print('Generador y alcance PASS, negativas sin escritura', invalid_cases(paths, folder),
          flush=True)


def decoded(line, prefix, length):
    """Contrastar el formato y el CRC con independencia del lector habitual."""
    check(line.startswith(prefix), 'Prefijo incorrecto')
    raw = base64.b64decode(line[len(prefix):], validate=True)
    check(len(raw) == length and base64.b64encode(raw) == line[len(prefix):], 'Base64 incorrecto')
    check(zlib.crc32(raw[:-4]) == int.from_bytes(raw[-4:], 'little'), 'CRC incorrecto')
    return raw


def expected(mode, edge, pair):
    """Determinar el contenido esperado sin reutilizar la aritmetica del emisor."""
    if edge == 50 and pair in (0, 2, 4):
        faults = {0: (7, 2, 0), 2: (8, 2, 1), 4: (13, 2, 2)}
        return bytes([138, *faults[pair]]), False
    control = pair % 8 in (0, 2)
    if not control and pair % 5 == 1:
        return bytes(4), False
    accepted = (pair + mode) % 9
    flags = (accepted | 48 if accepted else 9) | (64 if control or accepted else 0)
    temporary = pair == 47 if edge == 49 else pair < edge
    return bytes([flags]) + (0x012345 + pair).to_bytes(3, 'little'), temporary


def consume(lines, mode, edge):
    """Verificar cada octeto y comprobar por separado diagnostico y admision."""
    check(next(lines) == f'RUN {mode} {edge}'.encode(), 'Barrido distinto')
    packets = [decoded(next(lines), b'SO1 ', 36) for _ in range(16)]
    err = 3 if edge == 50 else int(edge == 49)
    check(next(lines) == f'SO1END count=48 err={err}'.encode(), 'Cierre SO1 incorrecto')
    bodies = []
    sweep = span_wire.Sweep(104)
    for turn, version in enumerate((3, 131)):
        for index in range(104):
            y = decoded(next(lines), b'Y1 ', 105)
            check(y[0] == version and int.from_bytes(y[1:3], 'little') == index,
                  'Version u orden Y1 incorrectos')
            if not turn:
                bodies.append(y[:101])
            else:
                check(bodies[index][1:] == y[1:101], 'Copias Y1 distintas')
            sweep.add(base64.b64encode(y))
    for group in range(8):
        first, second = packets[group], packets[group + 8]
        check(first[0] == 3 and second[0] == 131 and first[1:-4] == second[1:-4],
              'Copia SO1 distinta')
        check(first[1:3] == bytes([group, mode]) and first[3] < 64, 'Cabecera SO1 incorrecta')
        start = 8 + 12 * group
        link = zlib.crc32(b''.join(bodies[start:start + 12]))
        check(int.from_bytes(first[4:8], 'little') == link, 'Enlace Y1 incorrecto')
        for pos in range(6):
            detail, temporary = expected(mode, edge, 6 * group + pos)
            check(first[8 + 4 * pos:12 + 4 * pos] == detail and
                  ((first[3] >> pos) & 1) == temporary, 'Sonda o mascara distinta')

    saved = dict(count=48, err=err, packets=[base64.b64encode(p).decode('ascii') for p in packets])
    row = dict(mode=mode, solo=saved, transport=sweep.transport, **sweep.finish(104, 0))
    probes = soloarena_wire.diagnostic(row)
    for pair, probe in enumerate(probes):
        detail, temporary = expected(mode, edge, pair)
        if detail[0] == 138:
            check(probe.cycles is None and bytes([probe.state, probe.cause, probe.primary,
                                                  probe.shadow]) == detail,
                  'Diagnostico incorrecto')
        else:
            origin = 0 if not detail[0] else 2 if temporary else 1
            check(probe.primary == probe.shadow == origin and not probe.cause and
                  probe.state == detail[0] and probe.cycles == (int.from_bytes(detail[1:], 'little') or None),
                  'Duracion u origen incorrectos')
    if err:
        # Incluso falsificando el cierre debe rechazarse el cambio inverso o un error de sonda.
        saved['err'] = 0
        try:
            soloarena_wire.admitted(row)
        except ValueError:
            return
        raise ValueError('El lector admitio un barrido negativo')
    check(soloarena_wire.admitted(row) == probes, 'Lectura y diagnostico distintos')


def verify(output):
    """Cubrir todas las posiciones de cambio de origen y cada mascara posible."""
    lines = iter(output.splitlines())
    for mode in (2, 3):
        for edge in range(51):
            consume(lines, mode, edge)
    check(next(lines) == b'PARTIAL' and next(lines) == b'SO1END count=0 err=1',
          'Barrido parcial aceptado')
    for mask in range(64):
        for group in range(8):
            for version in (3, 131):
                packet = decoded(next(lines), b'SO1 ', 36)
                check(packet[:4] == bytes([version, group, 2, mask]), 'Mascara distinta')
                for pos in range(6):
                    slot = bytes([9, 170, 0, 0]) if mask >> pos & 1 else bytes(4)
                    check(packet[8 + 4 * pos:12 + 4 * pos] == slot, 'Desfase de mascara')
    check(next(lines, None) is None, 'Datos sin verificar')
    print('PASS 102 barridos, 4896 filas, 21216 Y1, 1632 SO1, 1024 paquetes de mascaras',
          flush=True)


def run(folder, bits):
    """Localizar las herramientas de la ABI solicitada sin fijar rutas de instalacion."""
    finder = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft Visual Studio/Installer/vswhere.exe'
    bat = subprocess.check_output([str(finder), '-latest', '-products', '*', '-requires',
                                   'Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
                                   '-find', f'VC/Auxiliary/Build/vcvars{bits}.bat'], text=True).strip()
    check(Path(bat).is_file(), f'Falta MSVC de {bits} bits')
    cmd = folder / 'compile.cmd'
    cmd.write_text('@echo off\ncall "' + bat + '" >NUL\nif errorlevel 1 exit /b 1\n'
                   'set CL=\nset _CL_=\ncl /nologo /std:c11 /utf-8 /O2 /W3 /WX '
                   f'/DHOST_BITS={bits} test.c /Fe:test.exe\n', encoding='ascii')
    print('MSVC', bits, flush=True)
    subprocess.run([str(cmd)], cwd=folder, check=True)
    output = subprocess.check_output([str(folder / 'test.exe')], cwd=folder)
    verify(output)
    return sha256(output).hexdigest()


def main(root):
    """Aislar la compilacion y exigir la misma salida de ambas arquitecturas."""
    with tempfile.TemporaryDirectory(dir=root / 'solo', prefix='transfer_') as tmp:
        folder = Path(tmp)
        sources(root, folder)
        check(run(folder, 32) == run(folder, 64), 'La salida depende del ancho de puntero')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Uso python -B soloarena_transfer_test.py RUTA_DE_COMPILACION')
    main(Path(sys.argv[1]).resolve())
