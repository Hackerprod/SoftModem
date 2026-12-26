# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepare a paired public SF5 phase experiment on staged receiver sources."""
from make_gap import once


ESTIMATE = r"""
/* A single receiver task owns the public result until the next call. */
int rot_mode, rot_ready, rot_angle, rot_coh, rot_len;
uint8_t rot_payload[128];

static bool rot_finite(float x)
{
    /* Inspect binary32 directly even when fast math assumes finite inputs. */
    uint32_t raw;
    memcpy(&raw, &x, sizeof raw);
    return (raw & 0x7f800000U) != 0x7f800000U;
}

/* The grant search has already joined its worker and left raw symbol zero
 * estimates in control. Read identical frequencies in the next slot. */
static bool rot_estimate(const uint32_t *words, int n, int start, int sf,
                         const struct dl_control_crs *control, float *rate)
{
    int off[NSYM];
    sym_offsets(off);
    int64_t first = (int64_t)start + off[0];
    int64_t last = (int64_t)start + off[7] + NFFT - 1;
    if (first < 0 || last * RS_DOWN > (int64_t)(n - 1) * RS_UP) return false;

    pusch_arena_reset();
    size_t mark = pusch_arena_mark();
    cplxf *fft = pusch_arena_alloc(sizeof(cplxf) * NFFT);
    cplxf *ref = pusch_arena_alloc(sizeof(cplxf) * NCRS);
    float *buf = pusch_arena_alloc(sizeof(float) * (2 * MAXPRB + 2 * NCRS + 8));
    if (!fft || !ref || !buf) {
        pusch_arena_rewind(mark);
        rot_len = -ENOMEM;
        return false;
    }
    demod_full_symbol(words, n, start, 7, fft, true);
    int k[NCRS];
    crs_ref(2 * sf + 1, 0, 0, ref, k, buf);
    cplxf cross = 0;
    float early = 0, late = 0;
    for (int p = 0; p < 2; p++) {
        int shift = p ? (PCI + 3) % 6 - PCI % 6 : 0;
        const cplxf *h = p ? control->h1 : control->h0;
        for (int i = 0; i < NCRS; i++) {
            cplxf y = grid_at(fft, k[i] + shift) * conjf(ref[i]);
            cross += y * conjf(h[i]);
            early += crealf(h[i] * conjf(h[i]));
            late += crealf(y * conjf(y));
        }
    }
    pusch_arena_rewind(mark);
    float norm = sqrtf(early) * sqrtf(late);
    float mag = sqrtf(crealf(cross * conjf(cross)));
    if (!rot_finite(norm) || !rot_finite(mag) || norm <= 0 || mag <= 0) return false;
    float angle = atan2f(cimagf(cross), crealf(cross));
    *rate = angle / (off[7] - off[0]);
    rot_angle = (int)lroundf(angle * 1000.0f);
    rot_coh = (int)lroundf(fminf(1.0f, mag / norm) * 1000.0f);
    return true;
}

"""


PAIR = r"""
/* Advance the interpolated channels to the data symbol. The second
 * reference is from symbol one only in the four port configuration. */
static inline void sfbc_soft(cplxf, cplxf, cplxf, cplxf, float [4], bool);
static inline void rot_pair(const struct dl_control_crs *control, const cplxf *grid,
                            int a, int b, bool odd, cplxf u, cplxf v, float bits[4])
{
    bool second = FOUR_PORTS && odd;
    int sx = second ? (PCI + 3) % 6 : PCI % 6;
    int sy = FOUR_PORTS ? sx : (PCI + 3) % 6;
    const cplxf *hx = second ? control->h1 : control->h0;
    const cplxf *hy = FOUR_PORTS ? (second ? g_h3 : g_h2) : control->h1;
    cplxf x = crs_interp(hx, sx, a) + crs_interp(hx, sx, b);
    cplxf y = crs_interp(hy, sy, a) + crs_interp(hy, sy, b);
    sfbc_soft(grid_at(grid, a), grid_at(grid, b), x * u, y * v, bits, true);
}

"""


DECODE = r"""    float rate = 0;
#if CONFIG_LTE_PHY_ANY_CELL
    /* Only this build keeps turbo storage separate from prefetched grids. */
    if (sf == 5 && (rot_mode == 0 || rot_mode == 1)) {
        if (grant.K % 8 || grant.K / 8 > (int)sizeof rot_payload) rot_len = -ENOSPC;
        else rot_ready = rot_estimate(words, n, start, sf, &control, &rate);
        if (rot_mode == 1) {
            if (!rot_ready) {
                gap_session.pre++;
                return rot_len;
            }
            control.rot_rate = &rate;
        }
    }
#endif
"""

SHADOW = r"""
    if (rot_ready && rot_mode == 0) {
        /* Borrow only this local descriptor after accounting for the baseline.
         * Turbo initializes the same decoder for a fresh code block each time. */
        struct gap_block *saved_gap_ptr = control.gap;
        control.gap = NULL;
        control.rot_rate = &rate;
        int ok = 0;
        int rc = pdsch_decode(words, n, start, sf, grant.rb_start, grant.nprb, grant.rv,
                              cfi, cinit, grant.K, bits, rot_payload, &ok, &control);
        control.rot_rate = NULL;
        control.gap = saved_gap_ptr;
        rot_len = rc < 0 ? rc : ok ? grant.K / 8 - (int)ESP_SDR_RAR_CRC_BYTES : 0;
        if (rot_len <= 0) batch_erase(rot_payload, sizeof rot_payload);
    } else if (rot_ready && rot_mode == 1) {
        rot_len = ret < 0 ? ret : crc ? grant.K / 8 - (int)ESP_SDR_RAR_CRC_BYTES : 0;
        if (rot_len > 0) memcpy(rot_payload, out, rot_len);
    }"""


def transform(s):
    """Limit the phase branch to explicit public grants and preserve the original CRC."""
    anchor = 'int first_cached_symbol;'
    s = once(s, anchor, anchor + '\n    const float *rot_rate;')
    anchor = 'static int pdsch_turbo(struct gap_block *gap,'
    s = once(s, anchor, PAIR + anchor + ' bool rotated,')
    s = once(s, 'const int limit = gap ? 8 : 4;', 'const int limit = (gap || rotated) ? 8 : 4;')
    s = once(s, 'pdsch_turbo(gap, tdec,', 'pdsch_turbo(gap, control && control->rot_rate, tdec,')
    anchor = 'int first = -1;\n\t\tfor (int sc=0; sc<nsc; sc++){'
    s = once(s, anchor, r"""cplxf u = 1, v = 1;
        if (control && control->rot_rate) {
            float a = *control->rot_rate * (offset[l] - offset[0]);
            float b = *control->rot_rate * (offset[l] - offset[1]);
            u = CMPLXF(cosf(a), sinf(a));
            v = FOUR_PORTS ? CMPLXF(cosf(b), sinf(b)) : u;
        }
        """ + anchor)
    anchor = 'if (FOUR_PORTS)\n\t\t\t\t\tsfbc_fstd(grid_at(grid, first)'
    s = once(s, anchor, """if (control->rot_rate)
                    rot_pair(control, grid, first, kabs, pair & 1, u, v, bits);
                else """ + anchor)
    anchor = 'DL_COLD int esp_sdr_si_from_capture('
    s = once(s, anchor, ESTIMATE + anchor)
    anchor = 'if (!words || !out || n <= 0 || sf < 0 || sf > 9) return -EINVAL;'
    s = once(s, anchor, """rot_ready = rot_angle = rot_coh = rot_len = 0;
    batch_erase(rot_payload, sizeof rot_payload);
    """ + anchor)
    anchor = '\tret = pdsch_decode(words, n, start, sf, grant.rb_start,'
    s = once(s, anchor, DECODE + anchor)
    anchor = 'if (control.gap) gap_finish(&block, ret);'
    return once(s, anchor, anchor + SHADOW)
