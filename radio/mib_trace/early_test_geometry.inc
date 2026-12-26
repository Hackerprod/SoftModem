/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Probar cada asignacion contigua de 1 a 50 PRB, ambos lados de DC. */
static void early_geometry_test(void)
{
    unsigned assignments = 0;
    for (int rb = 0; rb < 50; rb++) {
        for (int nr = 1; nr <= 50 - rb; nr++) {
            struct quality_row q = {};
            q.rb = rb; q.nr = nr; q.cfi = 1;
            smooth_table &table = test_table;
            epoch_work &work = test_work;
            cplxf *grid = test_grid;
            cplxf *td = test_td;
            memset(&table, 0, sizeof table);
            memset(&work, 0, sizeof work);
            for (int i = 0; i < NFFT; i++) { grid[i] = CMPLXF(0,0); td[i] = CMPLXF(0,0); }
            for (int sc = 0; sc < NUSED; sc++) grid[grid_bin(sc)] = CMPLXF(2.0f, 0.0f);
            for (int p = 0; p < 4; p++)
                for (int i = 0; i < NCRS; i++) table.h[p][i] = CMPLXF(1.0f, 0.0f);
            for (int r = 0; r < nr; r++)
                for (int kind = 0; kind < 2; kind++) {
                    struct smooth_dual *pairs = kind ? table.prb[r].crs : table.prb[r].data;
                    int count = kind ? 4 : 6;
                    for (int i = 0; i < count; i++) {
                        pairs[i].a.x = pairs[i].b.x = CMPLXF(1.0f, 0.0f);
                        pairs[i].a.y = pairs[i].b.y = CMPLXF(1.0f, 0.0f);
                        pairs[i].a.gain = pairs[i].b.gain = 1.0f;
                    }
                }
            struct dl_control_crs control = {};
            control.first_cached_symbol = 4;
            control.data[0] = grid;
            uint32_t words[1] = {0};
            struct early_witness rejected = {};
            early_open(false);
            assert(!early_prepare(words, 1, 0, &control, &q, &table, &work, td));
            assert(!early_close(&rejected, false) && rejected.status == 0);
            early_open(false);
            assert(early_prepare(words, 16000, 0, &control, &q, &table, &work, td));
            assert(early_current.i04 > 0 && early_current.pilot_count == 2 * NCRS);
            for (int sc = 12 * rb; sc < 12 * (rb + nr); sc++) {
                cplxf a, b;
                assert(early_delta(&work, &q, 0, sc, &a));
                assert(early_delta(&work, &q, 1, sc, &b));
                assert(epoch_finite(a) && epoch_finite(b));
            }
            assert(early_confirm(&work, &q, &table, grid));
            const unsigned de_count = early_expected_components(5, &q, 1, 3);
            const unsigned dm_count = early_expected_components(5, &q, 4, 6);
            const unsigned tail_count = early_expected_components(5, &q, 4, 13);
            assert(de_count && dm_count && tail_count && tail_count % 4 == 0);
            struct quality_moments de = {}, dm = {};
            de.n = (int)de_count; de.sum_abs = (float)de_count; de.sum_sq = (float)de_count;
            dm.n = (int)dm_count; dm.sum_abs = (float)dm_count; dm.sum_sq = (float)dm_count;
            early_current.components = tail_count;
            early_finish_metrics(&de, &dm, 5, &q);
            assert(early_current.metrics && !early_current.fault);
            struct early_witness result = {};
            assert(early_close(&result, true));
            assert(result.status == 1 && result.components == tail_count &&
                   result.de == 0 && result.dm == 0 && result.i04 > 0);
            assignments++;
        }
    }
    assert(assignments == 1275);
    puts("PASS EARLY geometria=1275 y limites DC");
}
