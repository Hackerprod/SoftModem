/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Este segundo binario inyecta errores de ejecucion y esquinas numericas. */
static int behavior, calls;
enum {
    CLEAN, MISSING, REPEATED, WRONG_SF, BAD_GRANT, BAD_RESULT, BAD_LENGTH,
    INVALID_STATE, WRONG_CFI, BAD_SYMBOL, BAD_GRID, BAD_OBSERVER, BAD_HEADER, END_FAULT
};
static int esp_sdr_si_from_capture(const uint32_t *words, int n, int start, int sf,
                                   uint8_t *payload, size_t capacity)
{
    ++calls;
    assert(words && n == burst_n && start >= 0 && sf == 5 && payload && capacity == 2);
    if (behavior == MISSING) return 0;
    if (behavior == INVALID_STATE) focal_attempt.state = FOCAL_SI;
    inputs_grid(start, 2, false);
    grant_pc = behavior == BAD_GRANT ? -1 : 1;
    primary_pc(behavior == WRONG_SF ? 6 : sf, 2);
    if (behavior == REPEATED) primary_pc(sf, 2);
    if (behavior == BAD_SYMBOL) focal_step(FOCAL_GRID, FOCAL_READ, false);
    if (behavior == BAD_GRID) focal_step(FOCAL_SYMBOL, FOCAL_GRID, true);
    if (behavior == BAD_OBSERVER) focal_attempt.state = 0;
    if (behavior == BAD_HEADER) focal_attempt.value[0] |= 0x80;
    si_used_cfi = behavior == WRONG_CFI ? 1 : 2;
    return behavior == BAD_RESULT ? -1 : behavior == BAD_LENGTH ? 3 : 0;
}

static void lifecycle_pc(void)
{
    uint32_t words = 0;
    uint8_t payload[2] = {0};
    phase_count = 9;
    const uint8_t empty[960] = {0};
    for (behavior = CLEAN; behavior < END_FAULT; behavior++) {
        focal_clear();
        calls = 0;
        int len = focal_capture(8, false, &words, 9, payload, sizeof payload);
        assert(len == (behavior == BAD_RESULT ? -1 : behavior == BAD_LENGTH ? 3 : 0));
        assert(calls == 1 && !focal_attempt.state && focal_fault == (behavior != CLEAN));
        assert((!memcmp(focal_points, empty, sizeof empty)) == (behavior != CLEAN));
        if (behavior == CLEAN) {
            uint8_t first[5];
            memcpy(first, focal_points[0][0], sizeof first);
            assert(focal_valid(first, 2) && !focal_valid(first, 1) && focal_valid(first, 0));
            assert(focal_capture(8, false, &words, 12, payload, sizeof payload) == 0);
            assert(focal_fault && calls == 2 && !memcmp(first, focal_points[0][0], sizeof first));
        }
    }
    behavior = CLEAN;
    const int invalid[] = {INT_MIN, -1, 0, 7, 9, 104, INT_MAX};
    for (int k = 0; k < 7; k++) {
        focal_clear();
        assert(!focal_capture(invalid[k], true, &words, 8, payload, sizeof payload));
        assert(focal_fault && !memcmp(focal_points, empty, sizeof empty));
    }
    for (int k = 0; k < 3; k++) {
        focal_clear();
        anchor_run = k != 0;
        twin_active = k != 1;
        focal_attempt.state = k == 2 ? FOCAL_ARMED : 0;
        assert(!focal_capture(8, true, &words, 8, payload, sizeof payload));
        assert(focal_fault && !memcmp(focal_points, empty, sizeof empty));
    }
    focal_clear();
    assert(!focal_fault && !focal_attempt.state && !memcmp(focal_points, empty, sizeof empty));
    puts("PASS ciclo de vida y vetos");
}

/* Recorrer todos los bytes de estado y ambos lados del intervalo de cuantizacion. */
static void numeric_pc(void)
{
    uint8_t row[5] = {0};
    for (unsigned i = 0; i < 256; i++) {
        row[0] = (uint8_t)i;
        row[3] = 0;
        assert(focal_valid(row, 0) == (i == 9 || i == 10 || i == 11 || i == 13 || i == 14));
        row[3] = 1;
        assert(focal_valid(row, 0) == (i == 9 || i == 10 || i == 11));
    }
    for (unsigned v = 0; v <= UINT16_MAX; ++v) {
        int s = v < 32768 ? (int)v : (int)v - 65536;
        row[0] = 9; row[1] = (uint8_t)v; row[2] = (uint8_t)(v >> 8); row[3] = row[4] = 0;
        assert(focal_valid(row, 1) == (s >= -10000 && s <= 10000));
        row[3] = row[1]; row[4] = row[2]; row[1] = row[2] = 0;
        assert(focal_valid(row, 1) == (v <= 20000));
    }
    float scores[3] = {1, 0, -1};
    const uint32_t special[] = {0x7f800000U, 0xff800000U, 0x7fc00000U, 0xffc00000U,
                                0x7fa00001U, 0xffa00001U};
    for (int i = 0; i < 6; ++i) {
        float bad;
        memcpy(&bad, &special[i], sizeof bad);
        assert(!focal_finite(bad));
        assert(!focal_grid(5, 1, bad, 1, 1, scores));
        assert(!focal_grid(5, 1, 1, bad, 1, scores));
        assert(!focal_grid(5, 1, 1, 1, bad, scores));
        for (int j = 0; j < 3; ++j) {
            float old = scores[j];
            scores[j] = bad;
            assert(!focal_grid(5, 1, 1, 1, 1, scores));
            scores[j] = old;
        }
    }
    assert(!focal_grid(5, 0, 1, 1, 1, scores) && !focal_grid(5, 4, 1, 1, 1, scores));
    assert(!focal_grid(6, 1, 1, 1, 1, scores) && !focal_grid(5, 1, 1, 1, -1, scores));
    assert(!focal_grid(5, 1, 1, 1.00001f, 1, scores));
    assert(!focal_grid(5, 1, 1, -1.00001f, 1, scores));
    assert(!focal_grid(5, 1, 1, 1, 0.25f, scores));
    assert(!focal_grid(5, 2, 0, 0, 1, scores));
    scores[2] = 1;
    assert(!focal_grid(5, 3, 1, 1, 1, scores));
    scores[2] = 0;
    const uint8_t *v = focal_attempt.value;
    assert(focal_grid(5, 1, 1, 0.03125f, 32, scores));
    assert((v[1] | (v[2]<<8)) == 313 && (v[3] | (v[4]<<8)) == 313);
    scores[0] = -1; scores[1] = -2; scores[2] = -2;
    assert(focal_grid(5, 1, -1, -0.03125f, 32, scores));
    assert((v[1] | (v[2]<<8)) == 65536-313 && (v[3] | (v[4]<<8)) == 313);
    scores[0] = 1; scores[1] = 0.999999f;
    assert(focal_grid(5, 1, 1, 1, 1, scores));
    assert(v[0] == 9 && !v[3] && !v[4]);
    focal_clear();
    puts("PASS estados=256 meritos=65536 margenes=65536 no_finitos=36 redondeos y empates");
}

/* Los tres primeros valores producen las correlaciones 2*x menos su suma.
 * Verificar tambien el resultado congelado sin usar la nueva aritmetica. */
static void contrast_pc(void)
{
    unsigned seen = 0, absent = 0, ties = 0, negative = 0;
    for (int a = -8; a <= 8; ++a)
        for (int b = -8; b <= 8; ++b)
            for (int c = -8; c <= 8; ++c) {
                const int w[3] = {a,b,c};
                int best = 0, second = -100;
                for (int k = 1; k < 3; ++k)
                    if (w[k] > w[best]) best = k;
                for (int k = 0; k < 3; ++k)
                    if (k != best && w[k] > second) second = w[k];
                const int energy = abs(a) + abs(b) + abs(c);
                const float den = energy ? (float)energy : 1;
                const float metric = (2*w[best]-a-b-c) / den;
                const float margin = 2*(w[best]-second) / den;
                const bool tie = w[best] == second;
                const int expected = best + 1;
                soft_pc[0] = (float)a;
                soft_pc[1] = (float)b;
                soft_pc[2] = (float)c;
                four_ports_pc = !!(seen & 1);
                float before = 0, after = 0;
                int x = 0, y = 0;
                pair_index = 0;
                assert(!coast_grid(float_grid(soft_pc, false), NULL, NULL, 5, &x, &before));
                pair_index = 0;
                assert(!pcfich_from_symbol(soft_pc, NULL, NULL, 5, &y, &after));
                assert(!focal_attempt.state && !memcmp(&before, &after, sizeof before));
                assert(x == y && x == expected);
                /* La salida entregada al receptor tampoco cambia al observarla. */
                pair_index = 0;
                focal_attempt.state = FOCAL_SYMBOL;
                assert(!pcfich_from_symbol(soft_pc, NULL, NULL, 5, &y, &after));
                assert(focal_attempt.state == FOCAL_GRID && x == y);
                assert(!memcmp(&before, &after, sizeof before));
                focal_clear();
                grant_pc = seen % 2;
                focal_attempt.state = FOCAL_ARMED;
                assert(primary_pc(5, expected) == grant_pc && focal_attempt.state == FOCAL_DONE);
                const uint8_t *v = focal_attempt.value;
                int signed_value = v[1] | (v[2]<<8);
                if (signed_value >= 32768) signed_value -= 65536;
                assert(v[0] == 8 + expected + 4*tie);
                assert(signed_value == lround(10000.0 * metric));
                assert((v[3] | (v[4]<<8)) == lround(10000.0 * margin));
                assert(focal_valid(v, grant_pc ? expected : 0));
                absent += !grant_pc;
                ties += tie;
                negative += metric < 0;
                ++seen;
                focal_clear();
            }
    assert(seen == 4913 && absent && ties && negative);
    printf("PASS correlaciones=%u sin_asignacion=%u empates=%u negativos=%u\n",
           seen, absent, ties, negative);
}

int main(void)
{
    lifecycle_pc();
    numeric_pc();
    contrast_pc();
    return 0;
}
