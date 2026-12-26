# SPDX-License-Identifier: AGPL-3.0-or-later
"""Genera el contraste SO1 sobre las dos fuentes verificadas de CONFIRMHOLD."""
from itertools import combinations
from pathlib import Path
import sys

from make_confirm import DL_SHA256, DUAL_DL_SHA256, DUAL_SHA256, checked, encoded, source
from make_confirmhold import CONFIRMHOLD_SHA256, confirmhold
from make_gap import once
import make_scratch


SOLO_SHA256 = 'a92703617043816ef50ba1d1dd1eb088de5f03a4123e72aeb95880036074c8d9'
SOLO_DL_SHA256 = '6239cc9bab17a8038eb4eac1fd1f2b96ed1ded672c744446d4434e7dffda6e62'


def fragment(name):
    """Exigir comentarios ASCII y finales de linea reproducibles."""
    return Path(__file__).with_name(name).read_text(encoding='ascii').rstrip('\n') + '\n'


def solo(text):
    """Prestar el resultado de SI hasta comparar la pareja y borrarlo en el bucle."""
    app = confirmhold(text)
    checked(encoded(app), CONFIRMHOLD_SHA256, 'CONFIRMHOLD app_main.c')
    start = app.index('/* Called only on public SF5 with an active inspection')
    stop = app.index('/* Freeze the estimate from all valid pilot angles', start)
    app = once(app, app[start:stop], fragment('solo_pair.inc') + '\n')
    app = once(app, '''static void inspect_capture(struct stats *s,const uint32_t *words,int cp,float cfo)
{
    uint8_t payload[JOIN_BYTES]={0};''',
               '''static void inspect_capture(struct stats *s,const uint32_t *words,int cp,float cfo,
                            struct solo_primary *primary, bool observe)
{
    uint8_t *payload = primary->payload;''')
    app = once(app, '    int len=esp_sdr_si_from_capture(words,burst_n,cp,5,payload,sizeof(payload));',
               '''    solo_active = observe && !rc ? primary : NULL;
    int len=esp_sdr_si_from_capture(words,burst_n,cp,5,payload,sizeof primary->payload);
    solo_active = NULL;
    primary->len = len;''')
    app = once(app, '        s->sib1+=prefix;', '''        primary->prefix = prefix;
        s->sib1+=prefix;''')
    app = once(app, '    discard(payload,sizeof(payload));\n', '')
    app = once(app, '        discard(late_rows, LATE_BYTES);',
               '        discard(late_rows, LATE_BYTES);\n        solo_clear();')
    app = once(app, '        inspect_capture(s,b.words,cp,fallback_cfo + applied_hz);',
               '''        struct solo_primary primary = {0};
        inspect_capture(s,b.words,cp,fallback_cfo + applied_hz, &primary,
                        measure && (i & 1) && valid_slot);''')
    reset = '            if ((i & 1) || !valid || row->crc) join_reset();\n        }\n'
    app = once(app, reset, '''            if (measure && (i & 1)) solo_finish(i, valid, &primary);
''' + reset + '        discard(&primary, sizeof primary);\n')
    report = 'static void span_report(void)\n{'
    app = once(app, report, report + '\n    solo_report();')
    before = '/* Solo al final del barrido. Mantener todos los indices aun ante fallos de salida. */'
    return once(app, before, fragment('solo_wire.inc') + '\n' + before)


def downlink(text):
    """Devolver la llamada exacta al observador antes de que gap_parsed la consuma."""
    dl = make_scratch.downlink(text)
    checked(encoded(dl), DL_SHA256, 'CONFIRMHOLD dl_rar.c')
    call = '    int result = tdec ? pdsch_turbo(gap, tdec, demi, K, out, crc_ok) : -ENOMEM;'
    dl = once(dl, '''    if (gap && subframe == 5 && tdec) {
        extern void sib_pair_llr(int16_t *, int, int);
        sib_pair_llr(demi, K, rv);
    }
''' + call, '''    unsigned *solo_iteration = NULL;
    if (gap && subframe == 5 && tdec) {
        extern unsigned *sib_pair_llr(int16_t *, int, int);
        solo_iteration = sib_pair_llr(demi, K, rv);
    }
''' + call + '''
    if (solo_iteration) {
        *solo_iteration = result || gap->stopped ? UINT32_MAX : gap->accepted;
    }''')
    before = 'int si_used_cfi, si_used_rv;'
    dl = once(dl, before, fragment('solo_phy.inc') + '\n' + before)
    return once(dl, '''\tstatic void *decoder;
\tif (!decoder) decoder = aligned_alloc(16, (sizeof(*control.decoder) + 15U) & ~(size_t)15U); /* as the banks */
\tcontrol.decoder = decoder;''',
                '''\tif (!si_decoder) si_decoder = aligned_alloc(16, (sizeof(*control.decoder) + 15U) & ~(size_t)15U);
\tcontrol.decoder = si_decoder;''')


def stage(args):
    """Comprobar los alias, ambas entradas y salidas completas antes de escribir."""
    paths = [Path(arg).resolve() for arg in args]
    existing = [path for path in paths if path.exists()]
    if (len(paths) != 4 or len(set(paths)) != 4 or
            (paths[0].name, paths[1].name) != ('dual.c', 'dual-dl.c') or
            any(a.samefile(b) for a, b in combinations(existing, 2))):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    src, dl, dst, dst_dl = paths
    app = solo(source(src, DUAL_SHA256))
    phy = downlink(source(dl, DUAL_DL_SHA256))
    app_bytes = checked(encoded(app), SOLO_SHA256, 'SOLO app_main.c')
    dl_bytes = checked(encoded(phy), SOLO_DL_SHA256, 'SOLO dl_rar.c')
    dst.write_bytes(app_bytes)
    dst_dl.write_bytes(dl_bytes)


if __name__ == '__main__':
    stage(sys.argv[1:])
