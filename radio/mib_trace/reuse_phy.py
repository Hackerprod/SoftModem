# SPDX-License-Identifier: AGPL-3.0-or-later
"""Conserva la FFT de pilotos del simbolo uno dentro de cada mascara de SI publica."""
from pathlib import Path

from make_gap import once
import make_dual_phy
import smooth_phy


DECL = r"""
struct reuse_row {
    unsigned calls, active, fail, bins, diff, want2, want3, used2, used3, llr, bad;
};
extern struct reuse_row reuse_rows[2];
"""


BEGIN = r"""    /* Cada mascara tiene su propia fila de agregados y su propia arena. */
    struct reuse_row *row = (sf == 5 || sf == 6) ? &reuse_rows[sf - 5] : NULL;
    if (row) row->calls++;
"""


PREPARE = r"""    /* Validar antes de leer la tabla o ceder memoria al segundo nucleo.
     * Contar por intervalo de indices, separado del recorrido por simbolo. */
    unsigned want[3] = {0}, used[3] = {0};
    for (int j = 0; j < 3; j++) {
        int count = cell_pdcch_nregs[j];
        if (!count || count % 9 || count > (int)(sizeof cell_pdcch_regs[j] /
                                                 sizeof cell_pdcch_regs[j][0])) goto original;
        counts[j] = count > 16 * 9 ? 16 * 9 : count;
        for (int i = 0; i < counts[j]; i++) {
            int reg = cell_pdcch_regs[j][i], first = reg % NUSED;
            int width = reg < 2 * NUSED ? 6 : 4;
            if (reg >= (j + 1) * NUSED || first > NUSED - width || first % width)
                goto original;
            if (reg >= NUSED && reg < 2 * NUSED) want[j]++;
        }
    }
    row->want2 += want[1];
    row->want3 += want[2];
    if (!want[1] || !want[2]) goto original;

    /* El asignador alinea a 16 bytes y comprueba el limite de cada reserva.
     * Solo los pilotos temporales dejan de estar vivos antes de los LLR. */
    _Static_assert(NUSED % 2 == 0 && NFFT > NUSED, "Invalid FFT dimensions");
    cplxf *fft = pusch_arena_alloc(sizeof(*fft) * NFFT);
    cplxf *h0 = pusch_arena_alloc(sizeof(*h0) * NCRS);
    cplxf *h1 = pusch_arena_alloc(sizeof(*h1) * NCRS);
    cplxf *compact = pusch_arena_alloc(sizeof(*compact) * NUSED);
    if (!fft || !h0 || !h1 || !compact) goto original;
    const size_t mark = pusch_arena_mark();
    const size_t ref_bytes = sizeof(cplxf) * NCRS;
    const size_t buf_bytes = sizeof(float) * (2 * MAXPRB + 2 * NCRS + 8);
    cplxf *ref = pusch_arena_alloc(ref_bytes);
    float *buf = pusch_arena_alloc(buf_bytes);
    if (!ref || !buf) goto original;

    esp_sdr_dl_set_cfo(cfo);
    demod_full_symbol(words, n, start, 1, fft, true);
    control_channel_crs_at(float_grid(fft, false), sf, 1, g_h2, g_h3, ref, buf);
    /* Mismo orden que grid_at. Omitir DC y las bandas de guarda. */
    const size_t half = NUSED / 2;
    memcpy(compact, fft + NFFT - half, half * sizeof(*compact));
    memcpy(compact + half, fft + 1, half * sizeof(*compact));
    demod_full_symbol(words, n, start, 0, fft, true);
    control_channel_crs(fft, sf, h0, h1, ref, buf);
    batch_erase(ref, ref_bytes);
    batch_erase(buf, buf_bytes);
    pusch_arena_rewind(mark);
    for (int j = 0; j < 3; j++) {
        soft[j] = pusch_arena_alloc(sizeof(float) * counts[j] * 8);
        if (!soft[j]) goto original;
    }

    for (int symbol = 0; symbol < 3; symbol++) {
"""


SHADOW_FFT = r"""        /* Conservar la segunda FFT original y contrastar ambos componentes. */
        if (symbol) demod_full_symbol(words, n, start, symbol, fft, true);
        if (symbol == 1) {
            cplxf sample;
            for (int k = 0; k < NUSED; k++) {
                sample = grid_at(fft, k);
                row->diff += memcmp(&sample, compact + k, sizeof(sample)) != 0;
                row->bins++;
            }
            batch_erase(&sample, sizeof(sample));
        }
"""


ACTIVE_FFT = r"""        /* El simbolo cero sigue en fft y el uno esta en compact. */
        if (symbol == 2) demod_full_symbol(words, n, start, symbol, fft, true);
"""


GATHER = r"""        for (int j = symbol; j < 3; j++) {
            const uint16_t *regs = cell_pdcch_regs[j];
            for (int i = 0; i < counts[j]; i++) {
                int location = regs[i] / NUSED;
                if (location > j) goto original;
                if (location != symbol) continue;
                int first = regs[i] % NUSED;
                float *out = soft[j] + 8 * i;
"""


SHADOW_REG = r"""                /* Solo la FFT original escribe los LLR entregados al decodificador. */
                pdcch_reg_llr(fft, h0, h1, first, symbol, out, false, false);
                if (symbol == 1) {
                    _Alignas(16) float candidate[8];
                    pdcch_reg_llr(compact, h0, h1, first, symbol, candidate, false, true);
                    used[j]++;
                    for (int b = 0; b < 8; b++) {
                        row->bad += memcmp(candidate + b, out + b, sizeof(*out)) != 0;
                        row->llr++;
                    }
                    batch_erase(candidate, sizeof(candidate));
                }
"""


ACTIVE_REG = r"""                if (symbol == 1) {
                    pdcch_reg_llr(compact, h0, h1, first, symbol, out, false, true);
                    used[j]++;
                } else {
                    pdcch_reg_llr(fft, h0, h1, first, symbol, out, false, false);
                }
"""


FINISH = r"""            }
        }
    }
    row->used2 += used[1];
    row->used3 += used[2];
    if (used[1] != want[1] || used[2] != want[2]) goto original;
    row->active++;
"""


def transform(source: str, shadow: bool) -> str:
    """Exige la mascara DUAL original y limita los cambios a su preparacion."""
    if not isinstance(shadow, bool):
        raise TypeError('Expected a boolean shadow flag')
    if ('struct reuse_row' in source or 'struct replica_row' in source or
            source.count(smooth_phy.DECL) != 1 or source.count(smooth_phy.PAIR) != 1):
        raise ValueError('Expected paired SMOOTH without REPLICA or REUSE')
    # Conservar public_mask, el borrado, los controles y el contrato del trabajador.
    base = Path(__file__).with_name('batch_mask.inc').read_text(encoding='ascii')
    expected = make_dual_phy.transform(base)
    signature = 'unsigned batch_mask('
    if source.count(signature) != 2 or source.count(expected) != 1:
        raise ValueError('Expected the unmodified public DUAL mask')
    helpers, body = expected.split(signature, 1)
    body = signature + body
    before, region = body.split('    /* The FFT and channel estimates are shared, never the REG order. */')
    _, after = region.split(make_dual_phy.PARALLEL)
    before = once(before, '    pusch_arena_reset();', BEGIN + '    pusch_arena_reset();')
    before = once(before, 'if (g_ports != 1 && g_ports != 2 && !FOUR_PORTS)',
                  'if (!FOUR_PORTS)')
    after = once(after, '\noriginal:\n', '\noriginal:\n    if (row) row->fail++;\n')
    fft, reg = (SHADOW_FFT, SHADOW_REG) if shadow else (ACTIVE_FFT, ACTIVE_REG)
    block = (helpers + DECL + 'struct reuse_row reuse_rows[2];\n\n' + before +
             PREPARE + fft + GATHER + reg + FINISH + make_dual_phy.PARALLEL + after)
    return once(source, expected, block)
