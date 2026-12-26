# SPDX-License-Identifier: AGPL-3.0-or-later
"""Banco MSVC de SOLOARENA con entradas sinteticas desde el punto de los LLR.

Usa las fuentes locales de srsRAN y los fragmentos de las dos imagenes de SI.
No abre puertos ni lee registros de campo. Las dos ABI de PC comprueban el
contrato de memoria y no miden capacidad disponible ni ciclos en la placa.
"""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile

from make_gap import once
from make_solo import SOLO_DL_SHA256
from truth_layout_test import body


HERE = Path(__file__).resolve().parent
CODEC_HASH = 'e25acb711d7e24010a625ef0f993eddf1aa0080deecbbc559057ca09a0b84a26'


def section(text, first, stop):
    """Exigir una sola entrada para cada bloque de codigo compilado."""
    if text.count(first) != 1:
        raise ValueError('Inicio ausente o duplicado ' + first)
    start = text.index(first)
    return text[start:text.index(stop, start + len(first))]


def codec_sources(root):
    """Fijar la revision local de todos los fuentes y cabeceras del turbo."""
    phy = root / 'src/components/lte_phy'
    headers = root / 'src/third_party/srsran/include/srsran'
    parts = ('cbsegm.c', 'crc.c', 'lte_phy_internal.h', 'tc_interl_lte.c',
             'turbodecoder.c', 'turbodecoder_gen.c', 'vecstub.c', 'include/esp_sdr/dl_decode.h')
    heads = ('config.h', 'phy/fec/cbsegm.h', 'phy/fec/crc.h', 'phy/fec/turbo/tc_interl.h',
             'phy/fec/turbo/turbodecoder.h', 'phy/fec/turbo/turbodecoder_gen.h',
             'phy/fec/turbo/turbodecoder_impl.h', 'phy/fec/turbo/turbodecoder_iter.h')
    files = {p: (phy / p).read_bytes() for p in parts}
    files.update({p: (headers / p).read_bytes() for p in heads})
    digest = sha256()
    for name in sorted(files):
        digest.update(name.encode('ascii') + b'\0' + sha256(files[name]).digest())
    if digest.hexdigest() != CODEC_HASH:
        raise ValueError('Cambio la revision del turbo o de la arena ' + digest.hexdigest())
    return {name: data.decode('utf8').replace('\r\n', '\n') for name, data in files.items()}


def codec(files, tmp):
    """Compilar la ruta generica sin cabeceras de radio, tipos complejos ni DLL."""
    for name, data in files.items():
        if name.startswith('phy/'):
            path = tmp / 'srsran' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data, encoding='utf8')
    config = section(files['config.h'], '// Useful macros', '// cf_t definition')
    (tmp / 'srsran/config.h').write_text('#pragma once\n#define SRSRAN_API\n' + config,
                                        encoding='utf8')
    code = '''
#include "srsran/phy/fec/turbo/turbodecoder.h"
#include "srsran/phy/fec/turbo/turbodecoder_gen.h"
#include "srsran/phy/fec/crc.h"
'''
    code += section(files['include/esp_sdr/dl_decode.h'], '#define ESP_SDR_RAR_CRC_BYTES ', '\n') + '\n'
    code += section(files['lte_phy_internal.h'], 'int pusch_arena_init(void);', '\ntypedef struct')
    vec = files['vecstub.c']
    # Registrar cada tamano realmente solicitado, tambien si el turbo rebobina.
    code += section(vec, '#ifndef PUSCH_ARENA_BYTES', 'void* pusch_arena_alloc(uint32_t size)')
    code += '''
static void *record_alloc(uint32_t size)
{
    void *p = arena_alloc(size);
    note_allocation(p, arena.used);
    return p;
}
#define arena_alloc record_alloc
'''
    code += section(vec, 'void* pusch_arena_alloc(uint32_t size)', 'cf_t* srsran_vec_cf_malloc(')
    code += '#undef arena_alloc\n'
    code += section(vec, 'void srsran_vec_sub_sss(', "/* srsRAN's debug hooks")
    cb = files['cbsegm.c']
    code += section(cb, 'const uint32_t tc_cb_sizes[', '/* Number of code blocks')
    code += body(cb, 'int srsran_cbsegm_cbindex(') + body(cb, 'int srsran_cbsegm_cbsize(')
    for signature in ('static void gen_crc_table(', 'int srsran_crc_init(',
                      'uint32_t srsran_crc_checksum_byte('):
        code += body(files['crc.c'], signature)
    inter = files['tc_interl_lte.c']
    code += inter[inter.index('const uint32_t f1_list['):] + '\n'
    generic = files['turbodecoder_gen.c']
    code += generic[generic.index('#define NUMSTATES '):] + '\n'
    # Solo se retiran las dependencias del SDK y atributos exclusivos de GCC.
    turbo = files['turbodecoder.c']
    code += turbo[turbo.index('srsran_tdec_16bit_impl_t gen_impl ='):] + '\n'
    return code


def instruments(dl):
    """Conservar el turbo, la limpieza y la copia de contadores de la imagen."""
    sessions = section(dl, 'enum gap_index {', '/* The synchronous monitor')
    # MSVC C11 no dispone de typeof. Nombrar los dos tipos no cambia su layout.
    for key, field in (('cost', 'unsigned long long cycles'), ('gap', 'unsigned grants, pre')):
        sessions = once(sessions, 'static struct {\n    ' + field,
                        'static struct ' + key + '_counters {\n    ' + field)
    saved = section(dl, 'unsigned public_grants;\n', 'void sched_save(void);')
    for key in ('cost', 'gap'):
        saved = once(saved, '__typeof__(' + key + '_session)', 'struct ' + key + '_counters')
    return (sessions + body(dl, 'static int pdsch_turbo(') +
            body(dl, 'static void batch_erase(void *data, size_t bytes)\n{') + saved +
            body(dl, 'void sched_save(void)\n{') + body(dl, 'void sched_restore(void)\n{'))


def primary(dl):
    """Conservar la reserva y el retorno de la primera decision tras el demapeo."""
    selection = (section(dl, 'int Kp_ = ', 'size_t mk = pusch_arena_mark();') +
                 section(dl, 'memcpy(wb, demi, sizeof(*wb) * outlen);', 'if (smt && !quality->invalid'))
    if (HERE / 'soloarena_primary.inc').read_text(encoding='ascii').strip() not in selection:
        raise ValueError('Cambio la seleccion del decodificador de la primaria')
    return selection


def sources(root, tmp):
    """Regenerar solo en un temporal y vincular la prueba a la imagen auditada."""
    import make_soloarena

    old = (root / 'solo/dl_rar.c').read_bytes()
    if sha256(old).hexdigest() != SOLO_DL_SHA256:
        raise ValueError('Referencia SOLO sin verificar')
    old = old.decode('utf8').replace('\r\n', '\n')
    app, phy = tmp / 'app_main.c', tmp / 'dl_rar.c'
    make_soloarena.stage([root / 'dual.c', root / 'dual-dl.c', app, phy])
    for path in (app, phy):
        data = path.read_bytes()
        staged = root / 'soloarena' / path.name
        if staged.exists() and staged.read_bytes() != data:
            raise ValueError('La copia de trabajo difiere en ' + path.name)
        print(path.name, sha256(data).hexdigest(), flush=True)
    dl = phy.read_text(encoding='utf8')
    if instruments(old) != instruments(dl):
        raise ValueError('Cambio el turbo o la gestion de contadores respecto a SOLO')
    for name, source in (('solo_phy', old), ('soloarena_types', dl), ('soloarena_phy', dl)):
        fragment = (HERE / (name + '.inc')).read_text(encoding='ascii').rstrip('\n') + '\n'
        if source.count(fragment) != 1:
            raise ValueError('Fragmento distinto en la imagen ' + name)
        (tmp / (name + '.inc')).write_text(fragment, encoding='ascii')
    (tmp / 'primary.inc').write_text(primary(dl), encoding='utf8')
    limits = section(app.read_text(encoding='utf8'), 'enum { JOIN_BYTES = ', '\n') + '\n'
    (tmp / 'actual.inc').write_text(limits + codec(codec_sources(root), tmp) + instruments(dl),
                                    encoding='utf8')


def compile_run(tmp, bits, asan):
    """Usar el compilador instalado con el ancho de puntero solicitado."""
    finder = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft Visual Studio/Installer/vswhere.exe'
    bat = subprocess.check_output([str(finder), '-latest', '-products', '*', '-requires',
                                   'Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
                                   '-find', f'VC/Auxiliary/Build/vcvars{bits}.bat'], text=True).strip()
    if not Path(bat).is_file():
        raise RuntimeError(f'Falta MSVC de {bits} bits')
    (tmp / 'test.c').write_bytes((HERE / 'soloarena_test_phy.inc').read_bytes())
    cmd = tmp / 'compile.cmd'
    flags = '/O1 /Z7 /fsanitize=address' if asan else '/O2'
    # Ejecutar bajo vcvars permite localizar el runtime de ASan de la ABI elegida.
    cmd.write_text('@echo off\ncall "' + bat + '" >NUL\nif errorlevel 1 exit /b 1\n'
                   'set CL=\nset _CL_=\ncl /nologo /std:c11 /I. /utf-8 /W3 '
                   f'{flags} /DHOST_BITS={bits} test.c /Fe:test.exe\n'
                   'if errorlevel 1 exit /b 1\n.\\test.exe\nexit /b %errorlevel%\n', encoding='ascii')
    subprocess.run([str(cmd)], cwd=tmp, check=True)


def run(root, asan=False):
    """Ningun producto de la prueba forma parte del directorio de compilacion."""
    with tempfile.TemporaryDirectory(prefix='soloarena-phy-') as folder:
        tmp = Path(folder)
        sources(root, tmp)
        print('Fuentes locales', CODEC_HASH, 'AddressSanitizer', asan, flush=True)
        for bits in (32, 64):
            compile_run(tmp, bits, asan)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Directorio de DUAL, SOLO y src')
    parser.add_argument('--asan', action='store_true', help='Usar AddressSanitizer de MSVC')
    args = parser.parse_args()
    run(args.root.resolve(), args.asan)
