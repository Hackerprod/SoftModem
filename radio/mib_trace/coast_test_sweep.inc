/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Verificar las entradas extremas sin depender de la marca de una fila real. */
static void limits_pc(void)
{
    unsigned cases = 0;
    phase_mode = 2;
    for (int inv = 0; inv <= 1; ++inv) {
        join_inverse = inv;
        for (int i = 8; i < 104; ++i) {
            int j = (i-8)/2;
            bool identity = j % 6 == 0;
            assert(coast_first(i, inv) == (((0x6 >> (j & 3)) & 1) ^ inv ^ (i & 1)));
            assert(gain_plan(i, inv) == GAIN_PLAN);
            for (int start = -1; start <= 365; ++start) {
                struct coast_history history = {0};
                struct coast_row row = {0};
                bool within = start >= 0 && start <= 364;
                assert(coast_start(i, 182, start, true, &history, &row) == within);
                if (within) {
                    assert(row.start == start && !(row.flags & COAST_APPLIED));
                    assert(history.seen && history.delta == start-182);
                }
                history = (struct coast_history){.delta=start-182, .seen=true};
                row = (struct coast_row){0};
                assert(coast_start(i, 182, 182, false, &history, &row) == (identity || within));
                if (identity || within) {
                    assert(row.start == (identity ? 182 : start));
                    assert(!!(row.flags & COAST_APPLIED) == !identity);
                    assert(history.seen && history.delta == start-182);
                }
                cases += 2;
            }
            struct coast_history history = {0};
            struct coast_row row = {0};
            assert(coast_start(i, 177, 177, false, &history, &row));
            assert(row.start == 177 && !(row.flags & COAST_APPLIED) && !history.seen);
            assert(!coast_start(i, 177, 178, false, &history, &row));
            cases += 2;
        }
    }
    assert(!coast_first(7, 1) && !coast_first(104, 0));
    assert(!gain_plan(7, 0) && !gain_plan(104, 1));
    fprintf(stderr, "PASS COAST limites y orden=%u\n", cases);
}

/* La fuente del decodificador se valida durante la calibracion y se fija
 * al llegar a PH8. Una ausencia no autoriza cambiar la clase de reserva. */
static void origins_pc(void)
{
    for (int from = SOLO_OWN; from <= SOLO_ARENA; ++from)
        for (int to = SOLO_OWN; to <= SOLO_ARENA; ++to)
            for (int i = 1; i < 104; ++i) {
                struct coast_history history = {0};
                assert(coast_origin(&history, 0, (enum solo_origin)from));
                bool valid = from == to || (i < 8 && from == SOLO_ARENA);
                assert(coast_origin(&history, i, (enum solo_origin)to) == valid);
            }
    fprintf(stderr, "PASS COAST transiciones de reserva=412\n");
}

/* Comprobar que una liberacion incompleta, un fallo de scratch o un
 * trabajador pendiente se observan antes de devolver los contadores. */
static void ledger_pc(void)
{
    reset_pc();
    struct coast_ledger first = {0};
    span_stats = (struct span_bank_stats){
        .n=1, .ok=1, .put=3, .get=3, .clear=1, .save=1, .load=1, .wipe=1
    };
    for (int i = 0; i < 2; ++i)
        reuse_rows[i] = (struct reuse_row){
            .calls=1, .active=1, .want2=144, .used2=144, .want3=1, .used3=1
        };
    dual_submit = dual_join = 2;
    dual_stack = 1024;
    dual_on = 1;
    assert(coast_done(&first));
    scratch_stats.err = 4;
    assert(!coast_done(&first));
    scratch_stats.err = 0;
    used_pc = 1;
    assert(!coast_done(&first));
    used_pc = 0;
    dual_on = 0;
    assert(!coast_done(&first));
    dual_on = 1;
    ++dual_submit;
    assert(!coast_done(&first));
    --dual_submit;
    assert(coast_done(&first));
    reset_pc();
}

/* El cotejo de dos aceptaciones se exige incluso con inicios distintos.
 * El mismo inicio tambien obliga a comparar dos agotamientos. */
static void comparison_pc(void)
{
    unsigned pairs = 0;
    for (int a = 1; a <= 9; ++a)
        for (int b = 1; b <= 9; ++b)
            for (int same = 0; same <= 1; ++same) {
                struct coast_trial x = {0}, y = {0};
                x.p.k = y.p.k = JOIN_BITS;
                x.p.origin = y.p.origin = SOLO_OWN;
                x.f.phase.grant = y.f.phase.grant = 1;
                x.f.join.accepted = a < 9;
                y.f.join.accepted = b < 9;
                x.code = a;
                y.code = b;
                struct coast_row row = {0};
                bool compare = same || (a < 9 && b < 9);
                coast_compare(&row, same != 0, &x, &y);
                assert(!!(row.flags & COAST_COMPARE) == compare);
                assert(!!(row.flags & COAST_SAME) == compare);
                assert(!!(row.flags & COAST_ERROR) == (same && a != b));
                row = (struct coast_row){0};
                y.p.k -= 16;
                coast_compare(&row, same != 0, &x, &y);
                assert(!!(row.flags & COAST_ERROR) == compare);
                assert(!(row.flags & COAST_SAME));
                ++pairs;
            }
    fprintf(stderr, "PASS COAST pares de estados=%u\n", pairs);
}

/* Ningun estado reservado se puede enviar como ausencia o agotamiento.
 * Verificar el cierre sin modificar el barrido que se va a serializar. */
static void states_pc(void)
{
    struct twin_storage *data = twin_data();
    uint8_t original = data->state[0];
    for (int arm = 0; arm < 2; ++arm)
        for (int state = 0; state <= 15; ++state) {
            struct coast_history history = {0};
            unsigned shift = 4*arm;
            data->state[0] = (uint8_t)((original & ~(15U << shift)) | (state << shift));
            assert(coast_valid(8, &history) == (data->state[0] == original));
        }
    data->state[0] = original;
    struct coast_row *r = &anchor_run->coast[0];
    for (int bit = 0; bit < 8; ++bit) {
        struct coast_history history = {0};
        r->flags ^= (uint8_t)(1U << bit);
        assert(!coast_valid(8, &history));
        r->flags ^= (uint8_t)(1U << bit);
    }
    if (fault == EMPTY) {
        struct coast_history history = {0};
        data->arena[0] |= 1U;
        assert(!coast_valid(8, &history));
        data->arena[0] &= (uint8_t)~1U;
    }
}

/* El cronometro por ranura pertenece al doble. La aplicacion debe seguir
 * proyectando la rejilla fija aun despues del retraso intencional. */
static void sweeps_pc(void)
{
    for (int mode = 2; mode <= 3; ++mode)
        for (join_inverse = 0; join_inverse <= 1; ++join_inverse)
            for (fault = 0; fault < RUNS; ++fault) {
                prepare(mode);
                struct stats s = {.regs=1};
                directed = join_inverse != 0;
                midpoint_read(&s, mode, join_inverse, -1, 0);
                balance_pc(PHASE_CAPACITY - 1);
                assert(opens == 1 && closes == 1 && saves == 96 && restores == 96);
                assert(!twin_active && !join_soft && !quality_current && !smooth_current);
                assert(!late_current && !epoch_current && !ticks && !reporting);
                assert(phase_count == 104 && s.si_attempts == 104 && s.si_cap == 104);
                assert(s.si_pairs == 104 && s.grants == primary_grants && s.si_crc == primary_crc);
                assert(s.sib1 == primary_crc && status_counts[0] == primary_crc && !status_counts[1]);
                assert(!prefix_mismatch && !conflict[0] && !conflict[1]);
                assert(errors_cfi == (fault == MASKS) && s.si_errors == (fault == MASKS));
                assert(grant_bins[0] == 104 - primary_grants && grant_bins[1] == primary_grants);
                assert(!grant_bins[2] && !grant_bins[3]);
                assert(valid_dt == 103 && grid_links == 103 && !grid_bad && grid_skips == 487);
                assert(!one_step && two_step == 7U + (fault == LATE_SLOT));
                assert(later == 96U - (fault == LATE_SLOT));
                assert(elapsed_dt == UINT64_C(2832000000) + 13*(103%7));
                assert(last_deadline - first_deadline == UINT64_C(2832000000));
                assert(turn == 1 + join_inverse && !shadow_calls);
                assert(wipes[2*sizeof(struct coast_trial)] == 96);
                assert(filled(twin_data()->circular, sizeof twin_data()->circular, 0));
                unsigned masks[2][16] = {0};
                for (int i = 0; i < PHASE_CAPACITY; ++i) {
                    int step = !i ? 0 : i < 8 ? 2 : 6;
                    if (fault == LATE_SLOT && (i == 14 || i == 15)) step += i == 14 ? 4 : -4;
                    assert(rows[i].step == step && rows[i].offset == 2850 - 13*(i%7));
                    assert(rows[i].phase == 2 * (mode-2) + 4 * (i%2));
                    assert(rows[i].grant == has_grant(i, false));
                    assert(rows[i].rv == (rows[i].grant ? join_rv(rows[i].phase) : -1));
                    assert(join_rows[i].mix == (i < 8));
                    bool join = i < 8 && i%2 && rows[i].grant && rows[i-1].grant && !rows[i-1].crc;
                    assert(join_rows[i].used == join);
                    unsigned five = rows[i].grant ? 1U : (unsigned)(i % 8);
                    if (fault == MASKS && i == 10) five = 2;
                    if (fault == MASKS && i == 12) five = 8;
                    ++masks[0][five];
                    ++masks[1][fault == MASKS && i == 11];
                }
                assert(!memcmp(mask_bins, masks, sizeof masks));
                if (fault == NORMAL || fault == EMPTY) states_pc();
                assert(!coast_emit(48, 0) && !coast_emit(0, 2));
                uint8_t packet[Y1_BYTES];
                assert(!y1_pack(packet, -1, 0) && !y1_pack(packet, 104, 0) && !y1_pack(packet, 0, 2));
                if (fault == PARTIAL) --phase_count;
                printf("RUN %d %d %d\n", mode, join_inverse, fault);
                assert(!pending && !ticks);
                reporting = 1;
                span_report();
                reporting = 0;
                assert(!pending && ticks == (fault == PARTIAL ? 208 : 306));
                assert(!anchor_run && !quality_rows && !late_rows && !phase_count);
                assert(filled(g_x0, 8192, 0) && filled(g_x1, QUALITY_BYTES, 0));
                assert(filled(rows, sizeof rows, 0) && filled(join_rows, sizeof join_rows, 0));
                guards();
            }
}
int main(void)
{
    limits_pc();
    origins_pc();
    ledger_pc();
    comparison_pc();
    handoff();
    sweeps_pc();
    puts("PASS transferencia COAST");
    midpoint_clocks();
    return 0;
}
