/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Probar prestamo, vista de bytes, limites exactos y cierre aislado. */
static void prism_memory_pc(void)
{
    unsigned char *base = (unsigned char *)&anchors;
    unsigned char expected[1152];
    assert(sizeof anchors == 1152 && PRISM_BYTES == 1152 && PRISM_ROW == 12);
    assert((uintptr_t)base % _Alignof(uint32_t) == 0);
    assert(!prism_active && !prism_fault);
    assert(!prism_slot(0, 0) && !prism_slot(95, 1) && !prism_slice(0, 1));

    memset(expected, 0xa7, sizeof expected);
    memcpy(base, expected, sizeof expected);
    prism_begin();
    memset(expected, 0, sizeof expected);
    assert(prism_active && !prism_fault && !memcmp(base, expected, sizeof expected));
    assert(prism_slice(0, 1) == base && prism_slice(1151, 1) == base + 1151);
    assert(!prism_slice(1152, 1) && !prism_slice(1151, 2));
    assert(!prism_slice(0, 0) && !prism_slice(SIZE_MAX, 1));
    assert(!prism_slice(SIZE_MAX, SIZE_MAX));

    const int invalid[] = {INT_MIN, -1, 96, INT_MAX};
    for (int i = 0; i < 4; ++i) {
        assert(!prism_slot(invalid[i], 0) && !prism_slot(invalid[i], 1));
        assert(!prism_slot(0, invalid[i]) && !prism_slot(95, invalid[i]));
    }
    for (int t = 0; t < 96; ++t)
        for (int side = 0; side < 2; ++side) {
            unsigned char *slot = prism_slot(t, side);
            size_t offset = (size_t)t * 12U + (size_t)side * 6U;
            assert(slot == base + offset && offset + 5 < sizeof anchors);
            memset(slot, (t * 2 + side + 1) & 255, 6);
            for (int b = 0; b < 6; ++b)
                assert(base[offset + (size_t)b] == (unsigned char)((t * 2 + side + 1) & 255));
        }
    assert(prism_slot(0, 0) == base && prism_slot(95, 1) == base + 1146);
    assert(prism_slot(95, 1)[5] == (unsigned char)192);

    /* Cualquier apertura duplicada falla cerrada y limpia toda la reserva. */
    prism_begin();
    assert(!prism_active && prism_fault && !memcmp(base, expected, sizeof expected));
    assert(!prism_slot(0, 0) && !prism_slice(0, 1152));
    prism_clear();
    assert(!prism_active && !prism_fault && !focal_attempt.metrics_ready);
    assert(!memcmp(base, expected, sizeof expected));

    /* El cierre siempre deja las metricas, la decision y los 1152 bytes limpios. */
    prism_begin();
    assert(prism_active && !prism_fault);
    focal_attempt.value[0] = FOCAL_VALID | FOCAL_TIE | 1;
    focal_attempt.c_code = 126; focal_attempt.d_code = 63; focal_attempt.metrics_ready = 1;
    prism_clear();
    assert(!prism_active && !prism_fault && !focal_attempt.metrics_ready &&
           focal_attempt.c_code == 0 && focal_attempt.d_code == 0 && !focal_attempt.state);
    assert(!memcmp(base, expected, sizeof expected));
    printf("PASS PRISM reserva=1152, 192 medidas, bordes y cierre\n");
}

/* Inyectar resultados conocidos en el mismo cierre que usa la llamada a SI. */
static void prism_capture_pc(void)
{
    uint32_t words[1] = {0};
    uint8_t payload[2] = {0};
    prism_clear();
    g_x0 = &test_twin;
    memset(test_twin.reserved, 0x7b, sizeof test_twin.reserved);

    /* Sin abrir tras la busqueda no se debe guardar ningun par de medidas. */
    phase_count = 9; capture_behavior = 0; capture_calls = 0;
    assert(prism_capture(8, false, words, 1, payload, sizeof payload) == 2);
    assert(capture_calls == 1 && prism_fault && !prism_active &&
           payload[0] == 0x5a && payload[1] == 0xa5);
    prism_clear();

    /* La primera lectura se guarda y se vuelve a validar al entrar. */
    prism_begin();
    assert(prism_active && !prism_fault && !memcmp(test_twin.reserved,
           (const uint8_t[8]){0}, sizeof test_twin.reserved));
    capture_calls = 0;
    assert(prism_capture(8, false, words, 2, payload, sizeof payload) == 2);
    assert(capture_calls == 1 && !prism_fault && prism_active);
    uint8_t first[PRISM_MEASURE_BYTES];
    memcpy(first, prism_slot(0, 0), sizeof first);
    assert(prism_valid(first, 1) && first[5] != 0);
    capture_behavior = 1;
    assert(prism_capture(8, false, words, 3, payload, sizeof payload) == 2);
    assert(prism_fault && !memcmp(first, prism_slot(0, 0), sizeof first));
    prism_clear();

    /* Limites PH103/B terminan en el byte 1151, sin extension de cola. */
    capture_behavior = 0; phase_count = 104;
    prism_begin();
    assert(prism_capture(103, true, words, 4, payload, sizeof payload) == 2);
    assert(!prism_fault && prism_valid(prism_slot(95, 1), 1));
    assert(prism_slot(95, 1) + 5 == (unsigned char *)&anchors + 1151);
    assert(sizeof anchors == 1152 && (uintptr_t)(prism_slot(95, 1) + 5) -
           (uintptr_t)&anchors == 1151);
    prism_clear();

    /* Una medida ausente, CFI discordante o error SI veta sin guardar bytes. */
    for (capture_behavior = 1; capture_behavior <= 4; ++capture_behavior) {
        phase_count = 9;
        prism_begin();
        assert(prism_capture(8, false, words, 5, payload, sizeof payload) != 0);
        assert(prism_fault && !prism_valid(prism_slot(0, 0), 1));
        prism_clear();
    }
    puts("PASS PRISM captura, error de calibracion, rechazo y cierre");
}
