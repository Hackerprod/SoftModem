/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Probar codigos, discrepancias, dispersion y vetos de energia. */
static void early_edges_test(void)
{
    struct quality_row q = {};
    q.rb = 10; q.nr = 4; q.cfi = 2;
    smooth_table &table = test_table;
    epoch_work &work = test_work;
    cplxf *grid = test_grid;
    cplxf *td = test_td;
    memset(&table, 0, sizeof table);
    memset(&work, 0, sizeof work);
    uint32_t words[1] = {0};
    struct dl_control_crs control = {};
    control.first_cached_symbol = 4;
    control.data[0] = grid;
    init_fixture(&table, grid, 2.0f);

    early_open(true);
    assert(early_is_active() && early_is_treated());
    quality_moments m={};early_add(&m,1.0f);assert(m.n==1);
    assert(early_prepare(words, 16000, 0, &control, &q, &table, &work, td));
    cplxf delta;
    assert(early_delta(&work, &q, 0, 12 * q.rb + 18, &delta));
    assert(crealf(delta) == 1.0f && cimagf(delta) == 0.0f);
    assert(early_confirm(&work, &q, &table, grid));
    float bits[4] = {1, 2, 3, 4};
    struct smooth_dual pair = {};
    pair.b.x = pair.b.y = CMPLXF(1.0f, 0.0f);
    assert(smooth_gain(&pair.b));
    assert(early_digest_pair(&pair, CMPLXF(1, 0), CMPLXF(1, 0), 0.75f, bits));
    const uint32_t first_digest = early_current.digest;
    bits[0] = 5.0f;
    assert(early_digest_pair(&pair, CMPLXF(1, 0), CMPLXF(1, 0), 0.75f, bits));
    assert(first_digest != early_current.digest && early_current.components == 8);
    struct quality_moments de = {}, dm = {};
    de.n = (int)early_expected_components(5, &q, q.cfi, 3);
    dm.n = (int)early_expected_components(5, &q, 4, 6);
    de.sum_abs = de.sum_sq = (float)de.n;
    dm.sum_abs = dm.sum_sq = (float)dm.n;
    early_current.components = early_expected_components(5, &q, 4, 13);
    early_finish_metrics(&de, &dm, 5, &q);
    early_current.changed = false;
    struct early_witness result = {};
    assert(early_close(&result, true) && result.status == 2);

    early_open(true);
    assert(early_prepare(words, 16000, 0, &control, &q, &table, &work, td));
    grid[grid_bin(6 * 12 + 3)] = CMPLXF(3.0f, 0.0f);
    assert(!early_confirm(&work, &q, &table, grid));
    assert(!early_close(&result, false) && result.status == 0);

    early_open(true);
    early_current.changed = true;
    early_current.ready = true;
    early_current.confirmed = true;
    early_current.metrics = true;
    early_current.components = 4;
    assert(early_close(&result, true) && result.status == 3);
    puts("PASS EARLY dispersion, digest, estados y rechazos");
}
