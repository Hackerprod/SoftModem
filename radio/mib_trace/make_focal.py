# SPDX-License-Identifier: AGPL-3.0-or-later
"""Instrumentar la decision primaria de SF5 en COAST sin realimentar el receptor."""
from itertools import combinations
from pathlib import Path
import sys

import make_coast
from make_confirm import DUAL_DL_SHA256, DUAL_SHA256, checked, encoded, source
from make_gap import once
from make_solo import fragment
from make_twin import section


FOCAL_SHA256 = 'c0831849970e2f6ecb6ce00d3d8e27476ee242121a1405380d4e5172f0ab10ef'
FOCAL_DL_SHA256 = '97cf4bcce7e08c9c62502ccf067e49f7e249c874d45d8566062792a19a9f4051'


def focal(text):
    """Acotar el observador a las dos primarias y enlazar los cuerpos C1 emitidos."""
    app = make_coast.coast(text)
    checked(encoded(app), make_coast.COAST_SHA256, 'COAST app_main.c')
    before = 'static void inspect_capture(struct stats *s,const uint32_t *words,int cp,float cfo,'
    app = once(app, before, fragment('focal_types_fw.inc') + '\n' +
               fragment('focal_memory_fw.inc') + '\n' + before)
    app = once(app, 'struct twin_primary *primary, bool observe)',
               'struct twin_primary *primary, bool observe, int focal_i)')
    app = once(app, '    int len=esp_sdr_si_from_capture(words,burst_n,cp,5,payload,sizeof primary->payload);',
               '''    int len = focal_i < 0 ?
        esp_sdr_si_from_capture(words,burst_n,cp,5,payload,sizeof primary->payload) :
        focal_capture(focal_i, false, words, cp, payload, sizeof primary->payload);''')
    app = once(app, 'inspect_capture(s, words, start, cfo, p, true);',
               'inspect_capture(s, words, start, cfo, p, true, i);')
    app = once(app, '&primary, anchor_run != NULL);', '&primary, anchor_run != NULL, -1);')
    app = once(app, 'p->len = esp_sdr_si_from_capture(words, burst_n, start, 5, p->payload, sizeof p->payload);',
               'p->len = focal_capture(i, true, words, start, p->payload, sizeof p->payload);')
    start = '    struct coast_history history = {0};\n    scratch_open();'
    app = once(app, start, '    focal_clear();\n' + start)
    app = once(app, 'static bool coast_emit(unsigned pair, unsigned round)',
               'static bool coast_emit(unsigned pair, unsigned round, uint32_t *focal_link)')
    crc = '        y1_le(packet + C1_BODY, esp_rom_crc32_le(0, packet, C1_BODY), 4);'
    app = once(app, crc, '        *focal_link = esp_rom_crc32_le(*focal_link, packet, C1_BODY);\n' + crc)
    marker = '/* Preservar las filas auditables aun en una sesion vetada.'
    app = once(app, marker, fragment('focal_wire_fw.inc') + '\n' + marker)
    marker = 'static void coast_report(void)\n{'
    app = once(app, marker, marker + '\n    uint32_t links[2][F1_COUNT] = {0};')
    app = once(app, 'if (!coast_emit(pair, round)) errors++;',
               'if (!coast_emit(pair, round, &links[round][pair / F1_PARENTS])) errors++;')
    end = '    printf("C1END count=%u err=%u\\n", count, errors);\n    vTaskDelay(PACED_TICKS);'
    app = once(app, end, end + '''
    focal_report(links, count, errors);
    discard(links, sizeof links);''')
    if app.count('vTaskDelay(PACED_TICKS);') != 6 or app.count('focal_capture(') != 3:
        raise ValueError('Numero inesperado de esperas o primarias FOCAL')
    return app


def downlink(text):
    """Observar el mismo argmax, las tres correlaciones y la salida de la rama original."""
    dl = make_coast.downlink(text)
    checked(encoded(dl), make_coast.COAST_DL_SHA256, 'COAST dl_rar.c')
    grid = section(dl, 'static int pcfich_from_grid(', 'static int pcfich_from_symbol(')
    score = '\tfloat best = -1e30f; int bcfi = 0;'
    body = once(grid, score, '''    const bool observed = focal_attempt.state == FOCAL_SYMBOL;
    float scores[3] = {0};
''' + score)
    winner = '\t\tif (cr > best) { best = cr; bcfi = q + 1; }'
    body = once(body, winner, winner + '\n        if (observed) scores[q] = cr;')
    result = '\t*cfi_out = bcfi; *metric_out = best / (e + 1e-9f);'
    body = once(body, result, result + '''
    if (focal_attempt.state) {
        const bool ok = observed && focal_grid(sf, bcfi, best, *metric_out, e, scores);
        focal_step(FOCAL_SYMBOL, FOCAL_GRID, ok);
        volatile float *erase = scores;
        for (int q = 0; q < 3; q++) erase[q] = 0;
    }''')
    dl = once(dl, grid, fragment('focal_types_fw.inc') + '\n' +
              fragment('focal_phy_fw.inc') + '\n' + body)
    dl = once(dl, '\t\t(void)pcfich_from_symbol(fft, h0, h1, subframe, cfi, &metric);',
              '''        focal_step(FOCAL_SI, FOCAL_SYMBOL, subframe == 5 && rnti == 0xffff);
        const int focal_rc = pcfich_from_symbol(fft, h0, h1, subframe, cfi, &metric);
        focal_step(FOCAL_GRID, FOCAL_READ, !focal_rc);''')
    primary = '\tint ret = pdcch_dl_grant(words, n, start, sf, &cfi, rnti, &grant, &control);'
    dl = once(dl, primary, '''    focal_step(FOCAL_ARMED, FOCAL_SI, sf == 5 && !cfi && rnti == 0xffff);
''' + primary + '''
    focal_step(FOCAL_READ, FOCAL_DONE, (ret == 0 || ret == 1) &&
               cfi == (focal_attempt.value[0] & 3));''')
    return dl


def stage(args):
    """Rechazar alias, destinos invalidos o fuentes alteradas antes de escribir."""
    paths = [Path(arg).resolve() for arg in args]
    existing = [path for path in paths if path.exists()]
    if (len(paths) != 4 or len(set(paths)) != 4 or
            (paths[0].name, paths[1].name) != ('dual.c', 'dual-dl.c') or
            any(a.samefile(b) for a, b in combinations(existing, 2))):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    src, dl, dst, dst_dl = paths
    for target in (dst, dst_dl):
        if not target.parent.is_dir() or (target.exists() and not target.is_file()):
            raise ValueError('Destino no disponible para FOCAL')
    app = focal(source(src, DUAL_SHA256))
    phy = downlink(source(dl, DUAL_DL_SHA256))
    app_bytes = checked(encoded(app), FOCAL_SHA256, 'FOCAL app_main.c')
    dl_bytes = checked(encoded(phy), FOCAL_DL_SHA256, 'FOCAL dl_rar.c')
    dst.write_bytes(app_bytes)
    dst_dl.write_bytes(dl_bytes)


if __name__ == '__main__':
    stage(sys.argv[1:])
