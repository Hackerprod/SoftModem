/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Validar la vista contra el objeto real, sin convertir anchors a otra matriz.
 * Las magnitudes del contrato se comprueban aparte de las constantes probadas. */
static void buoy_edges_pc(void)
{
    unsigned char *base = (unsigned char *)&anchors;
    unsigned char expected[1152];
    assert(sizeof anchors == sizeof expected && BUOY_BYTES == 960 && BUOY_ROW == 10);
    assert((uintptr_t)base % _Alignof(uint32_t) == 0);
    memset(expected, 0xa7, sizeof expected);
    memcpy(&anchors, expected, sizeof expected);
    assert(!buoy_active && !focal_fault);
    buoy_guard_pc(0, true);
    assert(!buoy_slot(0, 0) && !buoy_slot(95, 1) && !buoy_slice(0, 1));
    uint32_t words = 0;
    uint8_t payload[2] = {0};
    phase_count = 9;
    behavior = CLEAN;
    calls = 0;
    assert(!focal_capture(8, false, &words, 9, payload, sizeof payload));
    assert(calls == 1 && focal_fault && !focal_attempt.state && !buoy_active);
    focal_clear();
    buoy_guard_pc(0, false);
    assert(!memcmp(base, expected, sizeof expected));

    buoy_guard_pc(960, true);
    buoy_begin();
    assert(buoy_active && !focal_fault && !focal_attempt.state);
    memset(expected, 0, 960);
    assert(!memcmp(base, expected, 960));
    /* Barrer todos los intervalos interiores, vacios y que cruzan el limite. */
    for (size_t start = 0; start <= 961; ++start) {
        for (size_t size = 0; size <= 961; ++size) {
            const bool ok = size && start + size <= 960;
            assert(buoy_slice(start, size) == (ok ? base + start : NULL));
        }
        assert(!buoy_slice(start, SIZE_MAX) && !buoy_slice(SIZE_MAX, start));
    }
    assert(!buoy_slice(SIZE_MAX, SIZE_MAX));
    const int invalid[] = {INT_MIN, -1, 96, INT_MAX};
    for (int k = 0; k < 4; ++k) {
        assert(!buoy_slot(invalid[k], 0) && !buoy_slot(invalid[k], 1));
        assert(!buoy_slot(0, invalid[k]) && !buoy_slot(95, invalid[k]));
    }
    assert(!buoy_slot(0, 2) && !buoy_slot(95, 2));
    for (int n = 0; n < 192; ++n) {
        unsigned char *slot = buoy_slot(n / 2, n % 2);
        assert(slot == base + 5*n && (uintptr_t)slot % 4 == (unsigned)n % 4);
        memset(slot, n + 1, 5);
        memset(expected + 5*n, n + 1, 5);
        assert(!memcmp(base, expected, 960));
    }
    assert(buoy_slot(0, 0) == base && buoy_slot(95, 1) + 4 == base + 959);
    assert(base[0] == 1 && base[959] == 192);

    /* Impedir que otra apertura repare un intento interrumpido sin cierre. */
    buoy_begin();
    memset(expected, 0, 960);
    assert(!buoy_active && focal_fault && !buoy_slot(0, 0) && !memcmp(base, expected, 960));
    buoy_begin();
    assert(!buoy_active && focal_fault && !buoy_slot(95, 1));
    focal_clear();
    /* Un observador a medio terminar tampoco habilita un prestamo nuevo. */
    memset(base, 0x39, 960);
    focal_attempt.state = FOCAL_ARMED;
    buoy_begin();
    assert(!buoy_active && focal_fault && !focal_attempt.state && !memcmp(base, expected, 960));
    focal_clear();
    /* Probar las dos decisiones extremas con el observador real y su doble SI. */
    buoy_begin();
    assert(buoy_active && !focal_fault && !focal_attempt.state && !memcmp(base, expected, 960));
    assert(!focal_capture(8, false, &words, 9, payload, sizeof payload));
    assert(!focal_fault && focal_valid(base, 2));
    memcpy(expected, base, 5);
    phase_count = 104;
    assert(!focal_capture(103, true, &words, 11, payload, sizeof payload));
    assert(!focal_fault && focal_valid(base + 955, 2));
    memcpy(expected + 955, base + 955, 5);
    assert(!memcmp(base, expected, 960));
    assert(!focal_capture(103, true, &words, 14, payload, sizeof payload));
    assert(focal_fault && !memcmp(base, expected, 960));
    focal_clear();
    assert(!buoy_active && !focal_fault && !buoy_slot(95, 1));
    buoy_guard_pc(960, false);
    memset(expected, 0, 960);
    assert(!memcmp(base, expected, sizeof expected));
    discard(&anchors, sizeof anchors);
    fprintf(stderr, "PASS BUOY octetos=960 remanente=192 posiciones=192 intervalos=%u\n", 962U*962U);
}
