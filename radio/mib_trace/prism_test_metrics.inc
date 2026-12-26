/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Probar C y D con vectores sinteticos de resultado matematico conocido. */
static cplxf prism_pz(float re, float im)
{
    cplxf value;
    value.re = re;
    value.im = im;
    return value;
}
static float prism_special_float(uint32_t bits)
{
    float value;
    memcpy(&value, &bits, sizeof value);
    return value;
}
#define PRISM_PZ(re, im) prism_pz((float)(re), (float)(im))
static void prism_metrics_pc(void)
{
    float soft[32];
    int ks[16];
    cplxf hp[4][NCRS];
    uint8_t c = 255, d = 255;

    for (int r = 0; r < 4; ++r) {
        ks[4 * r] = 12 * r;
        ks[4 * r + 1] = 12 * r + 1;
        ks[4 * r + 2] = 12 * r + 2;
        ks[4 * r + 3] = 12 * r + 3;
    }
    for (int p = 0; p < 4; ++p)
        for (int i = 0; i < NCRS; ++i)
            hp[p][i] = PRISM_PZ(0.0f, 0.0f);

    /* Canales complejos proporcionales dan coherencia uno en los 16 pares. */
    for (int p = 0; p < 4; ++p)
        for (int r = 0; r < 4; ++r) {
            int j = 2 * r;
            hp[p][j] = PRISM_PZ(1.0f, 2.0f);
            hp[p][j + 1] = PRISM_PZ(3.0f, 6.0f);
        }
    for (int i = 0; i < 32; ++i) soft[i] = 1.0f;
    assert(prism_metrics(soft, ks, hp[0], hp[1], hp[2], hp[3], &c, &d));
    assert(c == 126 && d == 0);

    /* Una rotacion compleja comun no altera el modulo de coherencia. */
    for (int p = 0; p < 4; ++p)
        for (int r = 0; r < 4; ++r) {
            int j = 2 * r;
            hp[p][j] = PRISM_PZ(1.0f, 2.0f);
            hp[p][j + 1] = PRISM_PZ(-2.0f, 1.0f);
        }
    assert(prism_metrics(soft, ks, hp[0], hp[1], hp[2], hp[3], &c, &d));
    assert(c == 126 && d == 0);

    /* Fases opuestas en pares iguales se cancelan sin energia nula. */
    for (int p = 0; p < 4; ++p)
        for (int r = 0; r < 4; ++r) {
            int j = 2 * r;
            hp[p][j] = PRISM_PZ(1.0f, 0.0f);
            hp[p][j + 1] = PRISM_PZ(0.0f, r & 1 ? -1.0f : 1.0f);
        }
    assert(prism_metrics(soft, ks, hp[0], hp[1], hp[2], hp[3], &c, &d));
    assert(c == 0 && d == 0);

    /* Un par nulo es valido mientras los dos vectores de referencia tengan energia. */
    for (int p = 0; p < 4; ++p)
        for (int r = 0; r < 4; ++r) {
            int j = 2 * r;
            hp[p][j] = PRISM_PZ(1.0f, 0.0f);
            hp[p][j + 1] = PRISM_PZ(0.0f, r & 1 ? -1.0f : 1.0f);
        }
    hp[0][0] = PRISM_PZ(0.0f, 0.0f);
    hp[0][1] = PRISM_PZ(0.0f, 0.0f);
    assert(prism_metrics(soft, ks, hp[0], hp[1], hp[2], hp[3], &c, &d));
    assert(c == 8 && d == 0);

    /* C nulo significa vector de referencia completo nulo, no un par aislado. */
    memset(hp, 0, sizeof hp);
    assert(prism_metrics(soft, ks, hp[0], hp[1], hp[2], hp[3], &c, &d));
    assert(c == 127 && d == 0);

    for (int p = 0; p < 4; ++p)
        for (int r = 0; r < 4; ++r) {
            int j = 2 * r;
            hp[p][j] = PRISM_PZ(1.0f, 0.0f);
            hp[p][j + 1] = PRISM_PZ(0.0f, r & 1 ? -1.0f : 1.0f);
        }

    /* Dieciseis magnitudes no nulas y dieciseis ceros producen D = 1/2. */
    for (int i = 0; i < 32; ++i) soft[i] = i < 16 ? 1.0f : 0.0f;
    assert(prism_metrics(soft, ks, hp[0], hp[1], hp[2], hp[3], &c, &d));
    assert(d == 63 && c == 0);

    /* Un solo componente positivo alcanza la cota D = 31/32, codigo 122. */
    memset(soft, 0, sizeof soft);
    soft[31] = 1.0f;
    assert(prism_metrics(soft, ks, hp[0], hp[1], hp[2], hp[3], &c, &d));
    assert(d == 122 && c == 0);

    /* Escalar el vector finito no cambia la medida relativa de dispersion. */
    for (int i = 0; i < 32; ++i) soft[i] = i < 16 ? 7.0f : 0.0f;
    assert(prism_metrics(soft, ks, hp[0], hp[1], hp[2], hp[3], &c, &d));
    assert(d == 63 && c == 0);

    /* Solo el vector entero nulo usa el marcador 127. */
    memset(soft, 0, sizeof soft);
    assert(prism_metrics(soft, ks, hp[0], hp[1], hp[2], hp[3], &c, &d));
    assert(d == 127);

    /* El empaquetado conserva decision y cuantizaciones en los 48 bits exactos. */
    uint8_t old[FOCAL_BYTES] = {0};
    uint8_t packed[PRISM_MEASURE_BYTES] = {0};
    old[0] = FOCAL_VALID | FOCAL_TIE | 2;
    old[1] = 0xff; old[2] = 0xff;
    assert(prism_pack(packed, old, 63, 126));
    uint64_t expected = 2U | (UINT64_C(1) << 2) | (UINT64_C(1) << 3) |
                        (UINT64_C(0x7fff) << 4) | (UINT64_C(63) << 34) |
                        (UINT64_C(126) << 41);
    assert(prism_load48(packed) == expected && prism_valid(packed, 2));
    assert(!prism_valid(packed, 1));
    old[0] = FOCAL_VALID | FOCAL_TIE | 3;
    uint8_t prior[PRISM_MEASURE_BYTES];
    memcpy(prior, packed, sizeof prior);
    assert(!prism_pack(packed, old, 0, 0));
    assert(!memcmp(prior, packed, sizeof prior));
    old[0] = FOCAL_VALID | 1;
    assert(!prism_pack(packed, old, 128, 0));
    assert(!prism_pack(packed, old, 0, 128));

    /* Solo la condicion matematica de energia cero admite el marcador 127. */
    old[0] = FOCAL_VALID | FOCAL_TIE | 1;
    old[1] = old[2] = old[3] = old[4] = 0;
    assert(prism_pack(packed, old, 127, 127));
    assert(prism_valid(packed, 1));
    old[0] = FOCAL_VALID | FOCAL_TIE | 2;
    assert(!prism_pack(packed, old, 127, 126));
    assert(prism_valid(packed, 1));

    /* Nulos e invalidos se distinguen; ningun campo de salida cambia al vetar. */
    soft[0] = 1.0f;
    c = 33; d = 44;
    soft[17] = NAN;
    assert(!prism_metrics(soft, ks, hp[0], hp[1], hp[2], hp[3], &c, &d));
    assert(c == 33 && d == 44);
    soft[17] = 0.0f;
    hp[2][3] = PRISM_PZ(prism_special_float(UINT32_C(0x7f800000)), 0.0f);
    assert(!prism_metrics(soft, ks, hp[0], hp[1], hp[2], hp[3], &c, &d));
    assert(c == 33 && d == 44);
    hp[2][3] = PRISM_PZ(0.0f, 1.0f);

    /* Repetir un PRB o salir del intervalo de subportadoras debe vetar. */
    int saved = ks[4];
    ks[4] = ks[0];
    assert(!prism_metrics(soft, ks, hp[0], hp[1], hp[2], hp[3], &c, &d));
    ks[4] = saved;
    saved = ks[12];
    ks[12] = 600;
    assert(!prism_metrics(soft, ks, hp[0], hp[1], hp[2], hp[3], &c, &d));
    ks[12] = saved;

    /* DAZ/FTZ no debe convertir una escala subnormal uniforme en ausencia. */
    uint32_t tiny_bits = 1;
    float tiny;
    memcpy(&tiny, &tiny_bits, sizeof tiny);
    for (int i = 0; i < 32; ++i) soft[i] = tiny;
    for (int p = 0; p < 4; ++p)
        for (int r = 0; r < 4; ++r) {
            int j = 2 * r;
            hp[p][j] = PRISM_PZ(tiny, tiny);
            hp[p][j + 1] = PRISM_PZ(tiny, tiny);
        }
    const unsigned csr = _mm_getcsr();
    _mm_setcsr(csr | 0x8040U);
    const bool tiny_ok = prism_metrics(soft, ks, hp[0], hp[1], hp[2], hp[3], &c, &d);
    _mm_setcsr(csr);
    assert(tiny_ok && c == 126 && d == 0);
    printf("PASS PRISM metricas C/D, complejos, cero, no finitos y limites\n");
}
#undef PRISM_PZ
