/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Casos de conversion y memoria para la instrumentacion compilada en el PC. */
static void invalid_pair(struct quality_pair p)
{
    struct angle_row row = {0};
    angle_observe(&row, AG_11A, &p);
    assert(row.mask == AG_ERROR && same_bytes(row.pq, sizeof row.pq, 0));
    p = (struct quality_pair){1, 0, 1, 1};
    angle_observe(&row, AG_11B, &p);
    assert(row.mask == AG_ERROR && same_bytes(row.pq, sizeof row.pq, 0));
}
static void components(void)
{
    const float bad[] = {NAN, INFINITY, -INFINITY};
    for (int j = 0; j < 3; j++) {
        float x = bad[j];
        invalid_pair((struct quality_pair){x, 0, 1, 1});
        invalid_pair((struct quality_pair){1, x, 1, 1});
        invalid_pair((struct quality_pair){1, 0, x, 1});
        invalid_pair((struct quality_pair){1, 0, 1, x});
    }
    invalid_pair((struct quality_pair){0, 0, -1, 1});
    invalid_pair((struct quality_pair){0, 0, 1, -1});
    invalid_pair((struct quality_pair){0, 0, 0, 1});
    invalid_pair((struct quality_pair){0, 0, 1, 0});
    invalid_pair((struct quality_pair){FLT_MAX, 0, FLT_MIN, FLT_MIN});
    invalid_pair((struct quality_pair){0, -FLT_MAX, 1, 1});
    invalid_pair((struct quality_pair){-1.0001f, 0, 1, 1});
    invalid_pair((struct quality_pair){0, 1.0001f, 1, 1});
    struct angle_row row = {0};
    struct quality_pair p = {1, 0, 1, 1};
    angle_observe(&row, UINT_MAX, &p);
    assert(row.mask == AG_ERROR);
    for (int j = 0; j < AG_PAIRS; j++) {
        row = (struct angle_row){0};
        angle_observe(&row, j, &p);
        assert(row.mask == (1U << j) && row.pq[2*j] == 10000 && row.pq[2*j+1] == 0);
        angle_observe(&row, j, &p);
        assert(row.mask == AG_ERROR);
    }
    row = (struct angle_row){0};
    for (int j = AG_PAIRS - 1; j >= 0; j--) {
        struct quality_pair q = {0, 0, 1, 1};
        angle_observe(&row, j, &q);
    }
    assert(row.mask == AG_COMPLETE && same_bytes(row.pq, sizeof row.pq, 0));
    for (int k = -1; k <= 1; k += 2) {
        int16_t value = 0;
        assert(angle_component(k * 0.03125f, 1, &value) && value == k * 313);
        assert(angle_component(k * 1.00004f, 1, &value) && value == k * 10000);
        assert(!angle_component(k * 1.00006f, 1, &value) && value == k * 10000);
    }
}

/* Comprobar los trece campos con ambos extremos, fuera de rango y sin asignacion. */
static void storage(void)
{
    const int extreme[] = {INT16_MIN, INT16_MAX, INT16_MIN - 1, INT16_MAX + 1, INT_MIN, INT_MAX};
    for (int i = 7; i <= 8; i++)
        for (int j = 0; j < 13; j++)
            for (int e = 0; e < 6; e++) {
                setup(2);
                phase_count = i+1;
                angle_begin();
                struct quality_row *q = quality_current;
                *q = (struct quality_row){1,2,3,4,5,6,7,8,9,10,11,-1234,0};
                int *field[] = {&q->rb,&q->nr,&q->cfi,&q->k,&q->n0,&q->n1,&q->d0,&q->d1,
                                &q->f01,&q->f23,&q->t01,&q->angle,&q->invalid};
                *field[j] = extreme[e];
                int angle = q->angle, invalid = q->invalid;
                quality_current = NULL;
                angle_finish(i, true);
                const struct quality_saved *s = &quality_rows[i];
                struct angle_tracking read = angle_tracking_read(s);
                assert(read.angle == angle && read.invalid == invalid);
                uint8_t bytes[Y1_BYTES];
                bool ok = j != 12 && e < 2;
                assert(anchor_run->transport_error == !ok && y1_pack(bytes, i, 0) == ok);
                if (ok) {
                    int16_t recovered[13];
                    memcpy(recovered, s, sizeof recovered);
                    assert(recovered[j] == extreme[e]);
                }
                assert(same_bytes(&anchor_run->work, sizeof anchor_run->work, 0));
                guards();
            }
    setup(3);
    phase_count = 1;
    angle_begin();
    quality_current->n1 = INT_MAX;
    quality_current = NULL;
    angle_finish(0, false);
    assert(anchor_run->transport_error);
    setup(3);
    phase_count = 9;
    angle_begin();
    assert(angle_current());
    phase_count = PHASE_CAPACITY + 1;
    assert(!angle_current());
    phase_count = 8;
    assert(!angle_current());
    phase_count = 9;
    quality_current = NULL;
    angle_finish(8, true);
    assert(quality_rows[8].invalid && anchor_run->angles[0].mask == AG_ERROR);
    assert(!angle_emit(48, 0) && !angle_emit(0, 2));
    rows[8].ok = 2;
    assert(!angle_emit(0, 0));
    assert(!angle_valid(8, &anchor_run->angles[0]));
}

/* La norma y el angulo se prueban por separado, incluidos cero y la unidad. */
static void representation(void)
{
    setup(3);
    struct angle_row *a = &anchor_run->angles[0];
    assert(angle_valid(8, a));
    a->pq[1] = 1;
    assert(!angle_valid(8, a));
    a->pq[1] = 0;
    rows[8].grant = 1;
    for (int mask = 0; mask < 128; mask++) {
        a->mask = (uint16_t)mask;
        assert(angle_valid(8, a) == (mask == AG_COMPLETE));
    }
    a->mask = AG_COMPLETE;
    a->pq[0] = -10000;
    quality_rows[8].t01 = 10000;
    quality_rows[8].angle = 3142;
    assert(angle_valid(8, a));
    quality_rows[8].angle = -3142;
    assert(angle_valid(8, a));
    quality_rows[8].angle = 3140;
    assert(!angle_valid(8, a));
    quality_rows[8].angle = 3142;
    for (int j = 1; j < AG_PAIRS; j++) {
        a->pq[2*j] = 1;
        assert(angle_valid(8, a));
        a->pq[2*j + 1] = 1;
        assert(!angle_valid(8, a));
        a->pq[2*j] = a->pq[2*j + 1] = 0;
    }
    late_rows[8].t11b = 10000;
    a->pq[11] = -10000;
    assert(angle_valid(8, a));
    a->pq[11] = -10001;
    assert(!angle_valid(8, a));
    a->pq[11] = 10000;
    late_rows[8].t11b = 10001;
    assert(!angle_valid(8, a));
}
static void observer_tests(void)
{
    components();
    storage();
    representation();
}
