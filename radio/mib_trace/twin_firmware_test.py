# SPDX-License-Identifier: AGPL-3.0-or-later
"""Banco TWIN en PC. No usa puertos, capturas, registros ni la placa.

La prueba de tasa empieza con componentes sinteticas ya ecualizadas.
El banco de SOLOARENA ejecuta el turbo local con sus propios vectores.
El de transferencia sustituye los servicios de placa, los analizadores y el
turbo por respuestas controladas. No mide ni tiempo fisico ni recepcion.
"""
import argparse
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from unittest.mock import patch
import zlib

from angle_firmware_test import check, packet, section
from make_confirm import source
from make_solo import fragment
import make_soloarena
import soloarena_phy_test as codec
from truth_layout_test import body


HERE = Path(__file__).resolve().parent
NORMAL, HOLES, EMPTY, SHORT_WRITE, REVERSE, DAMAGE, OVER_CAL, OVER_OBS, PARTIAL, MASKS, LATE = range(11)


def exact(text, name):
    """Vincular cada fragmento al texto que ha generado la imagen TWIN."""
    content = fragment(name)
    check(text.count(content) == 1, 'Fragmento ausente o repetido ' + name)
    return content + '\n'


def rate_program(tmp, dl, files):
    """Tomar la tabla de tamanos con la huella de SOLOARENA y la aritmetica de TWIN."""
    cb = files['cbsegm.c']
    code = section(files['config.h'], '#define SRSRAN_ERROR ', '\n') + '\n'
    code += section(files['phy/fec/cbsegm.h'], '#define SRSRAN_NOF_TC_CB_SIZES ', '\n') + '\n'
    code += section(cb, 'const uint32_t tc_cb_sizes[', '/* Number of code blocks')
    code += body(cb, 'int srsran_cbsegm_cbindex(') + body(cb, 'int srsran_cbsegm_cbsize(')
    code += section(dl, '#define NCOLS_RM ', '#include <stdio.h>')
    code += section(dl, 'enum gap_index {', 'enum { COST_ACTIVE =')
    code += body(dl, 'static bool quality_finite(')
    for name in ('gain_types.inc', 'soloarena_types.inc', 'twin_types.inc'):
        code += exact(dl, name)
    code += body(dl, 'static inline float gain_quant(')
    code += exact(dl, 'twin_dematch.inc')
    (tmp / 'rate.inc').write_text(code, encoding='utf8')
    (tmp / 'rate.c').write_bytes((HERE / 'twin_test_rate.inc').read_bytes())


def build_run(tmp, bits, asan, programs):
    """Usar el compilador instalado sin limite de tiempo ni opciones heredadas."""
    finder = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft Visual Studio/Installer/vswhere.exe'
    vc = subprocess.check_output([str(finder), '-latest', '-products', '*', '-requires',
                                  'Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
                                  '-find', f'VC/Auxiliary/Build/vcvars{bits}.bat'], text=True).strip()
    check(Path(vc).is_file(), f'Falta MSVC de {bits} bits')
    flags = '/O1 /Z7 /fsanitize=address' if asan else '/O2'
    batch = tmp / 'compile.cmd'
    # Un aborto de MSVC puede tener codigo negativo y debe detener todo el banco.
    stop = 'if not "%errorlevel%"=="0" exit /b 1'
    commands = ['@echo off', 'call "' + vc + '" >NUL', stop,
                'set CL=', 'set _CL_=']
    for name in programs:
        # El banco original de SOLOARENA incluye avisos de conversion de srsRAN.
        strict = '' if name == 'turbo' else '/WX'
        commands += [f'cl /nologo /std:c11 /utf-8 /fp:strict /W3 {strict} /I. {flags} '
                     f'/DHOST_BITS={bits} {name}.c /Fe:{name}.exe',
                     stop, f'.\\{name}.exe >{name}.txt', stop]
    batch.write_text('\n'.join(commands) + '\n', encoding='ascii')
    subprocess.run([str(batch)], cwd=tmp, check=True)
    return [(tmp / (name + '.txt')).read_bytes() for name in programs]


def turbo_program(root, tmp, app, dl, files):
    """Reutilizar el banco real de SOLOARENA tras cotejar su frontera con TWIN."""
    ref = source(root / 'soloarena/dl_rar.c', make_soloarena.SOLOARENA_DL_SHA256)
    old = source(root / 'solo/dl_rar.c', make_soloarena.SOLO_DL_SHA256)
    check(codec.instruments(ref) == codec.instruments(dl), 'Cambio el turbo o los contadores')
    limits = section(app, 'enum { JOIN_BYTES = ', '\n') + '\n'
    primary = section(ref, 'int Kp_ = ', 'size_t mk = pusch_arena_mark();')
    check(dl.count(primary.rstrip()) == 1, 'Difiere la reserva para el primer vector')
    # En este banco la entrada ya esta desentrelazada. Copiarla con la misma
    # cola que acaba de demostrar el ensayo de twin_unpack por separado.
    primary += section(ref, 'memcpy(wb, demi, sizeof(*wb) * outlen);', 'demi = wb;')
    primary += section(dl, 'demi = wb;', 'if (smt && !quality->invalid')
    check(primary == codec.primary(ref), 'Cambio la entrega o la reserva de la primaria')
    for name, text in (('solo_phy.inc', old), ('soloarena_types.inc', dl), ('soloarena_phy.inc', dl)):
        (tmp / name).write_text(exact(text, name), encoding='ascii')
    (tmp / 'primary.inc').write_text(primary, encoding='utf8')
    (tmp / 'actual.inc').write_text(limits + codec.codec(files, tmp) + codec.instruments(dl),
                                    encoding='utf8')
    (tmp / 'soloarena_tests.inc').write_bytes((HERE / 'soloarena_test_phy.inc').read_bytes())
    # Probar tambien el cierre de SI incluso al fallar antes del turbo.
    types = section(files['include/esp_sdr/dl_decode.h'], 'struct esp_sdr_rar_dl_grant {', '\n') + '\n'
    types += section(dl, 'struct dl_control_crs {', 'static cplxf crs_interp(')
    types += section(dl, 'struct smooth_row {', 'extern struct smooth_row *smooth_current;')
    types += section(dl, 'struct late_row {', 'struct epoch_counts {')
    types += section(dl, 'enum {\n    LATE_B =', 'static void batch_erase(')
    types += body(dl, 'static void gap_finish(')
    types += section(dl, 'static bool pdsch_has_crs(', 'static int pdsch_turbo(')
    si = exact(dl, 'twin_release.inc') + section(
        dl, 'int si_used_cfi, si_used_rv;', 'static struct pusch_workspace msg4_turbo_workspace')
    (tmp / 'si_types.inc').write_text(types, encoding='utf8')
    (tmp / 'si.inc').write_text(si, encoding='utf8')
    (tmp / 'turbo.c').write_bytes((HERE / 'twin_test_release.inc').read_bytes())


def reject_generation(build, paths, folder):
    """Toda entrada incorrecta debe dejar intactos tanto los origenes como los destinos."""
    count = 0
    a, b, c, d = paths

    def reject(args):
        nonlocal count
        before = [p.read_bytes() for p in paths]
        try:
            build.stage(args)
        except ValueError:
            check(before == [p.read_bytes() for p in paths], 'Escritura con entrada incorrecta')
            count += 1
            return
        raise ValueError('Generacion aceptada con una entrada incorrecta')

    for case in ([], paths[:3], paths + [c], [b, a, c, d], [a, b, a, d], [a, b, c, b],
                 [a, b, c, c], [a, b, c, folder], [a, b, c, folder / 'missing' / 'out']):
        reject(case)
    for index, p in enumerate(paths):
        alias = folder / f'alias{index}'
        os.link(p, alias)
        reject([a, b, c, alias] if p != d else [a, b, alias, d])
    for p in (a, b):
        data = p.read_bytes()
        p.write_bytes(data + b' ')
        try:
            reject(paths)
        finally:
            p.write_bytes(data)
    for name in ('DUAL_SHA256', 'DUAL_DL_SHA256', 'TWIN_SHA256', 'TWIN_DL_SHA256'):
        with patch.object(build, name, '0' * 64):
            reject(paths)
    for name in ('twin_types.inc', 'twin_memory.inc', 'twin_pair.inc',
                 'twin_dematch.inc', 'twin_wire.inc', 'soloarena_primary.inc',
                 'soloarena_types.inc', 'soloarena_phy.inc', 'twin_release.inc'):
        def damaged(value):
            return ('TWIN_NEGATIVE\n' if value == name else '') + fragment(value)

        with patch.object(build, 'fragment', damaged):
            reject(paths)
    print('PASS generacion rechazos sin escritura', count, flush=True)


def generate(root, tmp):
    """Usar copias locales de DUAL y verificar las huellas en los dos modos de Python."""
    import make_twin as build

    paths = [tmp / name for name in ('dual.c', 'dual-dl.c', 'app_main.c', 'dl_rar.c')]
    a, b, c, d = paths
    for path in (a, b):
        path.write_bytes((root / path.name).read_bytes())
    for options in ([], ['-O']):
        subprocess.run([sys.executable, '-B', *options, HERE / 'make_twin.py', *paths],
                       cwd=tmp, check=True)
        for path, digest in ((c, build.TWIN_SHA256), (d, build.TWIN_DL_SHA256)):
            data = path.read_bytes()
            check(sha256(data).hexdigest() == digest, 'Huella distinta ' + path.name)
            check(b'\n' not in data.replace(b'\r\n', b''), 'Finales distintos ' + path.name)
            staged = root / 'twin' / path.name
            if staged.is_file():
                check(data == staged.read_bytes(), 'Difiere la imagen preparada ' + path.name)
    for path in (c, d):
        print(path.name, sha256(path.read_bytes()).hexdigest(), flush=True)
    reject_generation(build, paths, tmp)
    return c.read_text(encoding='utf8'), d.read_text(encoding='utf8')


def transfer_program(tmp, app, dl):
    """Ejecutar las funciones de planificacion, mascaras, prestamo y publicacion completas."""
    code = body(app, 'static void discard(void *data')
    code += '''
/* Un observador externo comprueba el resultado del borrado de cada objeto. */
static unsigned wipes[256];
static void observe_wipe(void *p, size_t n)
{
    discard(p, n);
    assert(filled(p, n, 0));
    if (n < sizeof wipes / sizeof *wipes) ++wipes[n];
}
#define discard observe_wipe
'''
    code += body(app, 'static uint64_t projected_at(')
    code += section(dl, 'enum gap_index {', 'enum { COST_ACTIVE =')
    code += section(app, 'static int turn, first_turn,', 'static void inspect_si(')
    code += section(app, 'static int verdict(const struct cfi_pair *p)', 'extern void sched_save(void);')
    code += section(app, '/* SPAN conserva los 80', '/* Retain the existing aggregate')
    inspect = section(app, 'static void inspect_capture(', '/* Check known-good, truncated')
    inspect += section(app, 'static int late_arm(int i)', 'struct trace {')
    transfer = section(dl, '    /* Registrar la procedencia', '    if (smt && !quality->invalid')
    for name in ('twin_types.inc', 'twin_memory.inc', 'twin_pair.inc', 'twin_wire.inc'):
        exact(code, name)
    for name, data in (('application.inc', code), ('inspect.inc', inspect),
                       ('handoff.inc', transfer)):
        (tmp / name).write_text(data, encoding='utf8')
    (tmp / 'transfer.c').write_bytes((HERE / 'twin_test_transfer.inc').read_bytes())


def assigned(i, case):
    """Las ausencias sinteticas no dependen de la decision de ninguna rama."""
    return case != EMPTY and (case != HOLES or i % 11 >= 2)


def slot(i, inv, case):
    """Reconstruir cada campo a partir de los estimulos, sin consultar el emisor ni el lector."""
    if i < 8:
        return (257 + 33 * i, i % 9 or 9) if assigned(i, case) else (0, 0)
    j, half = divmod(i - 8, 2)
    weighted = (0, 1, 1, 0)[j % 4] ^ half ^ inv
    if not assigned(i, case):
        return bytes([weighted]) + bytes(27), 0, False
    control = j % 6 == 0
    same = control or i % 13 == 0
    a = i % 9 or 9
    b = a if same else ((2 * i + 1) % 9 or 9) if i % 5 else 9
    compare = same or max(a, b) < 9
    flags = (7 if weighted else 2) + (16 if i % 3 else 0) + (480 if i % 2 else 0)
    flags |= ((a < 9) << 9) | ((b < 9) * 3 << 10) | ((i < 51) << 12)
    flags |= (compare * 3 << 13) | (control << 15)
    raw = struct.pack('<7Hh3f', flags, 10, 11+i, 12, 7+i, 4, 5100+i, i-5100, i/4, i/2,
                      i/8 if i % 3 else 0)
    return raw, a + 16*b, same


def counters(inv, case):
    """Calcular GAP desde las decisiones primarias sinteticas incluyendo PH0 a PH7."""
    totals = Counter()
    for i in range(104):
        if not assigned(i, case):
            continue
        state = i % 9
        active = i >= 8 and bool(((i-8)//2 % 4 in (1, 2)) ^ inv ^ (i % 2))
        prefix = 'a' if state else 'x'
        totals['g'] += 1
        totals['x' if not state else f'i{state}'] += 1
        totals['cx' if not state else 'cb' if state <= 4 else 'cr'] += 1
        if state:
            totals['ub' if state <= 4 else 'ur'] += 1
        totals[prefix + 'p'] += 1632
        totals[prefix + 'e'] += 1632
        totals[prefix + 'z'] += 12 if active else 10
        totals[prefix + 'c'] += 257 + 33*i if i < 8 else (7 if active else 11) + i
    return totals


def interop(mode, inv, case, t1, end, y1):
    """Contrastar ambas rondas C con el lector y exigir los vetos aun falseando el cierre."""
    import span_wire
    import twin_wire

    sweep = span_wire.Sweep(104)
    row = dict(mode=mode, inv=inv, twin=dict(count=None, err=None, packets=[]),
               transport=sweep.transport, gap=counters(inv, case))
    for line in (*t1, end):
        twin_wire.consume(row, line)
    for line in y1:
        sweep.add(line[3:])
    row.update(sweep.finish(104, 0))
    if case not in (NORMAL, HOLES, EMPTY):
        for attempt in range(1 if case == SHORT_WRITE else 2):
            if attempt:
                row['twin']['err'] = 0
            try:
                twin_wire.admitted(row)
            except ValueError:
                continue
            raise ValueError(f'Admitido el caso negativo {case}, intento {attempt}')
        return False
    observations = twin_wire.admitted(row)
    check(len(observations) == 96, 'Faltan posiciones')
    for i, x in enumerate(observations, 8):
        check((x is not None) == assigned(i, case), f'Asignacion distinta PH{i}')
        if x is not None:
            raw, state, same = slot(i, inv, case)
            check((x.flags, x.primary, x.secondary, x.same_input) ==
                  (int.from_bytes(raw[:2], 'little'), state & 15, state >> 4, same),
                  f'Decision distinta PH{i}')
    return True


def verify_y1(lines, mode, case, missing, size):
    """Verificar la calibracion sin LATE, la fase, la paridad s8 y el calendario en ambas rondas."""
    bodies, wire = {}, []
    for turn, version in enumerate((3, 131)):
        for i in range(size):
            if i == missing:
                continue
            wire.append(next(lines))
            raw = packet(wire[-1], b'Y1 ', 105)
            check(struct.unpack_from('<BH', raw) == (version, i), 'Orden de Y1')
            if turn:
                check(raw[1:-4] == bodies[0, i][1:], 'Segunda copia Y1 distinta')
            bodies[turn, i] = raw[:-4]
            step = 0 if not i else 2 if i < 8 else 6
            if case == LATE and i in (14, 15):
                step = 10 if i == 14 else 2
            phase = 2*(mode-2) + 4*(i % 2)
            rv = (0, 2, 3, 1)[phase//2] if assigned(i, case) else -1
            check(struct.unpack_from('<Ibb', raw, 4) == (step, phase, rv), f'Paso fase RV PH{i}')
            check(struct.unpack_from('<q', raw, 20)[0] == step*4_800_000, f'Ciclos PH{i}')
            check(raw[28] & 3 == int(i < 8) + 2*int(i == 1 and assigned(0, case)), 'JOIN incorrecto')
            if i < 8:
                check(raw[80:101] == bytes(21), 'Datos LATE de calibracion')
            else:
                j = (i - 8)//2
                parity = (j//2 % 2) ^ (j//4 % 2) ^ (mode-2)
                check(raw[94] & 5 == 1 + 4*parity, f'Paridad s8 PH{i}')
    check(next(lines) == f'Y1END count={size} err={2 if missing else 0}'.encode(), 'Cierre Y1')
    return bodies, wire


def verify_t1(t1, pairs, bodies, mode, inv, case):
    """Verificar el enlace completo y las dos filas, incluidos controles y agotamientos."""
    first = {}
    for line, (turn, j) in zip(t1, pairs, strict=True):
        raw = packet(line, b'T1 ', 72)
        version, pair, actual, inverse, link = struct.unpack_from('<BBBBI', raw)
        check((version, pair, actual, inverse) == ((2, 130)[turn], j, mode, inv), 'Cabecera T1')
        if turn:
            check(raw[1:-4] == first[j], 'Copias distintas de T1')
        else:
            first[j] = raw[1:-4]
        i = 8 + 2*j
        chain = b''.join(bodies[r, k] for r in range(2) for k in (i, i+1))
        if j < 16:
            chain += bodies[0, j//2] + bodies[1, j//2]
        check(zlib.crc32(chain) == link and raw[67] < 64, 'Enlace o bits reservados T1')
        if case in (DAMAGE, MASKS, LATE):
            changes = {DAMAGE: range(8, 26), MASKS: range(10, 18), LATE: (14, 15)}
            for h in range(2):
                check(bool(raw[8+28*h] & 8) == (i+h in changes[case]), 'Veto de fila T1')
            continue
        clip, cal = slot(j//2, inv, case) if j < 16 else (0, 0)
        check(raw[64] == clip.to_bytes(2, 'little')[j % 2], 'Recorte de calibracion')
        extra = cal if j % 2 == 0 else 0
        for h in range(2):
            expected, state, same = slot(i+h, inv, case)
            if case == REVERSE and i+h == 103:
                expected = bytes([expected[0], expected[1] | 16]) + expected[2:]
            check(raw[8+28*h:36+28*h] == expected and raw[65+h] == state, f'Contenido T1 PH{i+h}')
            extra |= same << (4 + h)
        check(raw[67] == extra, 'Estado de calibracion o igualdad de entradas')


def verify(output):
    """Contabilizar todas las filas, incluso las incompletas y los errores deliberados."""
    lines = iter(output.splitlines())
    n_y = n_t = admitted = blocked = failures = 0
    errors = (0, 0, 0, 1, 1, 20, 6, 4, 1, 8, 3)
    for mode in (2, 3):
        for inv in (0, 1):
            for case, err in enumerate(errors):
                check(next(lines) == f'RUN {mode} {inv} {case}'.encode(), 'Orden de barridos')
                size = 103 if case == PARTIAL else 104
                count = 0 if case == PARTIAL else 48
                missing = {OVER_CAL: 4, OVER_OBS: 21}.get(case)
                pairs = [(r, j) for r in range(2) for j in range(count)
                         if missing not in (8+2*j, 9+2*j, j//2 if j < 16 else -1)]
                t1 = [next(lines) for _ in pairs]
                end = next(lines)
                check(end == f'T1END count={count} err={err}'.encode(), f'Cierre T1 {end!r}')
                bodies, y1 = verify_y1(lines, mode, case, missing, size)
                verify_t1(t1, pairs, bodies, mode, inv, case)
                failures += err
                n_t += len(t1)
                n_y += len(y1)
                if case not in (PARTIAL, OVER_CAL, OVER_OBS):
                    if interop(mode, inv, case, t1, end, y1):
                        admitted += 1
                    else:
                        blocked += 1
    check(next(lines) == b'PASS transferencia TWIN' and next(lines, None) is None, 'Fin inesperado')
    print(f'PASS transferencia 44 barridos Y1={n_y} T1={n_t} errores T1 previstos={failures} '
          f'lector admitidos={admitted} vetados={blocked} incompletos={44-admitted-blocked}', flush=True)


def main(root, asan):
    """Aislar todos los programas bajo TEMP y exigir resultados reproducibles en las dos ABI."""
    with tempfile.TemporaryDirectory(prefix='twin-host-') as folder:
        tmp = Path(folder)
        app, dl = generate(root, tmp)
        files = codec.codec_sources(root)
        print('Fuentes turbo', codec.CODEC_HASH, flush=True)
        rate_program(tmp, dl, files)
        turbo_program(root, tmp, app, dl, files)
        transfer_program(tmp, app, dl)
        outputs = []
        for bits in (64, 32):
            print('MSVC', bits, 'ASan', asan, flush=True)
            rate, turbo, transfer = build_run(tmp, bits, asan, ('rate', 'turbo', 'transfer'))
            check(rate.startswith(b'PASS dematch') and turbo.splitlines()[-2:] == [
                b'PASS SOLOARENA PHY sintetico en PC', b'PASS limpieza SI salidas=48'],
                'Cierre incompleto')
            print(rate.decode('ascii').strip(), flush=True)
            print('\n'.join(turbo.decode('ascii').splitlines()), flush=True)
            verify(transfer)
            outputs.append((rate, turbo.replace(f'ABI {bits}'.encode(), b'ABI'), transfer))
        check(outputs[0] == outputs[1], 'La salida depende del ancho de puntero')
        print('PASS TWIN PC transferencia SHA256', sha256(transfer).hexdigest(), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Directorio de DUAL, SOLO, SOLOARENA y src')
    parser.add_argument('--asan', action='store_true', help='Comprobar memoria con MSVC ASan')
    args = parser.parse_args()
    main(args.root.resolve(), args.asan)
