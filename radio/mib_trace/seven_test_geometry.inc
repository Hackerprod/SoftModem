/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Pruebas de mezcla piloto y testigo completamente sinteticas. */
static cplxf seven_test_ref(unsigned i)
{
    static const cplxf values[4] = {cplxf(1, 0), cplxf(0, 1), cplxf(-1, 0), cplxf(0, -1)};
    return values[i & 3U];
}

static cplxf seven_test_interp(const cplxf *h, int offset, int tone)
{
    float position = (float)(tone - offset) / 6.0f;
    if (position <= 0.0f) return h[0];
    if (position >= 99.0f) return h[99];
    int i = (int)position;
    float f = position - (float)i;
    return h[i] * (1.0f - f) + h[i + 1] * f;
}

static cplxf seven_test_channel(unsigned port, unsigned pilot)
{
    return cplxf((float)(3U * port + pilot + 1U) * 0.0625f,
                 (float)((int)port - (int)pilot + 3) * 0.125f);
}

static void seven_test_geometry(void)
{
    unsigned cases = 0;
    for (int residue = 0; residue < 6; residue++) {
        PCI = residue;
        for (int rb = 0; rb < 50; rb++) {
            for (int nr = 1; nr <= 50 - rb; nr++) {
                quality_row q = {rb, nr};
                smooth_table table = {};
                cplxf grid[600], ref[NCRS];
                int k[NCRS];
                for (int p = 0; p < 4; p++)
                    for (int i = 0; i < NCRS; i++) table.h[p][i] = seven_test_channel(p, i);
                for (int tone = 0; tone < 600; tone++)
                    grid[tone] = cplxf((float)((tone * 5 + 11) % 123) * 0.0625f,
                                       (float)((tone * 7 + 1) % 87) * -0.125f);
                for (int i = 0; i < NCRS; i++) {
                    k[i] = 6 * i + residue;
                    ref[i] = seven_test_ref((unsigned)i + 3U);
                }
                const int first = 2 * rb, end = 2 * (rb + nr);
                for (unsigned mode = 0; mode < 3; mode++) {
                    const bool treated = mode != 1;
                    const bool unchanged = mode == 2;
                    smooth_table sample = table;
                    cplxf values[600];
                    memcpy(values, grid, sizeof values);
                    if (unchanged)
                        for (int p = 0; p < 2; p++)
                            for (int i = first; i < end; i++)
                                values[k[i] + (p ? ((residue + 3) % 6 - residue % 6) : 0)] =
                                    sample.h[p][i] * ref[i];
                    for (int r = 0; r < nr; r++)
                        for (int mode_crs = 0; mode_crs < 2; mode_crs++) {
                            int n = mode_crs ? 4 : 6;
                            for (int j = 0; j < n; j++) {
                                smooth_dual *pair = mode_crs ? &sample.prb[r].crs[j] :
                                                              &sample.prb[r].data[j];
                                pair->a.x = cplxf(0.5f, 0.125f);
                                pair->b.x = cplxf(999.0f, -2.0f);
                                pair->b.y = cplxf(-0.25f, 0.5f);
                                pair->b.gain = 4.0f;
                            }
                        }
                    seven_open(treated);
                    assert(seven_mix_s7(sample.h, &q, values, ref, k));
                    assert(seven_state.changed == (treated && !unchanged));
                    for (int p = 0; p < 4; p++)
                        for (int i = 0; i < NCRS; i++) {
                            cplxf expected = table.h[p][i];
                            if (treated && p < 2 && i >= first && i < end) {
                                int shift = p ? ((residue + 3) % 6 - residue % 6) : 0;
                                cplxf pilot = values[k[i] + shift] * std::conj(ref[i]);
                                expected = 0.5f * expected + 0.5f * pilot;
                            }
                            assert(sample.h[p][i] == expected);
                        }
                    assert(sample.prb[0].data[0].b.x == cplxf(999.0f, -2.0f));
                    assert(seven_refresh_x(&sample, &q));
                    assert(seven_state.s8_seen);
                    for (int r = 0; r < nr; r++)
                        for (int mode_crs = 0; mode_crs < 2; mode_crs++) {
                            int tones[12], count = 0;
                            for (int j = 0; j < 12; j++)
                                if (!mode_crs || j % 3 != residue % 3)
                                    tones[count++] = 12 * (rb + r) + j;
                            for (int j = 0; j < count / 2; j++) {
                                smooth_dual *pair = mode_crs ? &sample.prb[r].crs[j] :
                                                              &sample.prb[r].data[j];
                                assert(pair->a.x == cplxf(0.5f, 0.125f));
                                assert(pair->b.y == cplxf(-0.25f, 0.5f));
                                if (!treated) {
                                    assert(pair->b.x == cplxf(999.0f, -2.0f));
                                    assert(pair->b.gain == 4.0f);
                                    continue;
                                }
                                int port = j & 1;
                                int offset = port ? (residue + 3) % 6 : residue % 6;
                                cplxf expected = seven_test_interp(sample.h[port], offset, tones[2 * j]) +
                                                 seven_test_interp(sample.h[port], offset, tones[2 * j + 1]);
                                assert(std::abs(pair->b.x - expected) <
                                       0.00008f * (1.0f + std::abs(expected)));
                                float gain = 2.0f / (std::norm(expected) + std::norm(pair->b.y));
                                assert(std::abs(pair->b.gain - gain) < 0.00012f * (1.0f + gain));
                            }
                        }
                    seven_state.calls = 1;
                    seven_state.assigned = 1;
                    seven_state.hashed = true;
                    seven_state.components = 8;
                    seven_state.sealed = true;
                    seven_witness witness = {};
                    assert(seven_close(&witness, true));
                    assert(witness.status == (treated ? (unchanged ? 2U : 3U) : 1U));
                    assert(witness.components == 8U);
                    cases++;
                }
            }
        }
    }
    assert(cases == 22950U);
    printf("PASS SEVEN geometry cases=%u\n", cases);
}

static bool seven_test_finish(bool treated, bool unchanged, bool perturb, seven_witness *result)
{
    PCI = 4;
    quality_row q = {3, 2};
    smooth_table table = {};
    cplxf grid[600] = {}, ref[NCRS];
    int k[NCRS];
    for (int p = 0; p < 4; p++)
        for (int i = 0; i < NCRS; i++) table.h[p][i] = seven_test_channel((unsigned)p, (unsigned)i);
    for (int i = 0; i < NCRS; i++) { k[i] = 6 * i + PCI % 6; ref[i] = seven_test_ref((unsigned)i); }
    if (unchanged)
        for (int p = 0; p < 2; p++)
            for (int i = 2 * q.rb; i < 2 * (q.rb + q.nr); i++) {
                int shift = p ? ((PCI + 3) % 6 - PCI % 6) : 0;
                grid[k[i] + shift] = table.h[p][i] * ref[i];
            }
    seven_open(treated);
    seven_state.calls = 1;
    seven_state.assigned = 1;
    if (!seven_seed(&table, &q)) return false;
    for (int i = 0; i < 8; i++) {
        seven_hash_float((float)i * 0.25f + ((perturb && i == 0) ? 0.125f : 0.0f));
        seven_hash_float((float)i * -0.5f);
        seven_hash_float(1.0f);
        seven_state.components++;
    }
    if (treated && !seven_mix_s7(table.h, &q, grid, ref, k)) return false;
    seven_state.sealed = true;
    if (!seven_refresh_x(&table, &q)) return false;
    return seven_close(result, true);
}

static void seven_test_witness(void)
{
    seven_witness control = {}, changed = {}, identity = {}, different_input = {};
    assert(seven_test_finish(false, false, false, &control));
    assert(seven_test_finish(true, false, false, &changed));
    assert(seven_test_finish(true, true, false, &identity));
    assert(seven_test_finish(false, false, true, &different_input));
    assert(control.status == 1 && changed.status == 3 && identity.status == 2);
    assert(control.digest == changed.digest && control.components == changed.components);
    assert(control.digest == identity.digest && control.components == identity.components);
    assert(control.digest != different_input.digest);

    seven_open(true);
    seven_state.calls = seven_state.assigned = 1;
    seven_state.hashed = seven_state.sealed = true;
    seven_state.components = 1;
    smooth_table table = {};
    quality_row q = {0, 1};
    assert(!seven_refresh_x(&table, &q));
    seven_witness witness = {};
    assert(!seven_close(&witness, true) && witness.status == 0);

    seven_open(true);
    seven_state.calls = seven_state.assigned = 1;
    seven_state.hashed = seven_state.sealed = true;
    seven_state.components = 1;
    int k[NCRS] = {};
    cplxf grid[600] = {}, ref[NCRS] = {};
    PCI = 0;
    for (int i = 0; i < NCRS; i++) { k[i] = i * 6; ref[i] = cplxf(1, 0); }
    assert(seven_mix_s7(table.h, &q, grid, ref, k));
    assert(!seven_mix_s7(table.h, &q, grid, ref, k));
    assert(!seven_close(&witness, true) && witness.status == 0);

    seven_open(true);
    seven_state.calls = seven_state.assigned = 1;
    seven_state.hashed = seven_state.sealed = true;
    seven_state.components = 1;
    assert(!seven_close(&witness, true) && witness.status == 0);

    seven_open(false);
    assert(seven_close(&witness, false) && witness.status == 0 &&
           witness.digest == 0 && witness.components == 0);
    seven_open(false);
    seven_state.calls = 1;
    assert(seven_close(&witness, false) && witness.status == 0);
    seven_open(false);
    seven_state.calls = seven_state.assigned = 1;
    assert(!seven_close(&witness, false) && witness.status == 0);

    seven_open(true);
    seven_open(false);
    assert(!seven_close(&witness, false) && witness.status == 0);

    seven_open(true);
    table = smooth_table{};
    grid[0] = cplxf(NAN, 0.0f);
    PCI = 0;
    for (int i = 0; i < NCRS; i++) { k[i] = i * 6; ref[i] = cplxf(1, 0); }
    q = {0, 1};
    assert(!seven_mix_s7(table.h, &q, grid, ref, k));
    assert(!seven_close(&witness, false));

    seven_open(true);
    seven_hash_float(NAN);
    assert(!seven_close(&witness, false));
    printf("PASS SEVEN witness, identity, omission, duplicate, nonfinite and cleanup\n");
}
