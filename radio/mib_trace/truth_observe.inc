/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* El espacio pertenece a TRUTH solo entre el inicio de LATE y su informe. */
enum {
    TRUTH_OFFSET = LATE_OFFSET + LATE_BYTES,
    TRUTH_PAIRS = (PHASE_CAPACITY - ANCHOR_CAL) / 2,
    TRUTH_GROUP = 4, TRUTH_BODY = 2 + TRUTH_GROUP * 6,
    TRUTH_BYTES = TRUTH_BODY + 4, TRUTH_CHARS = TRUTH_BYTES / 3 * 4
};
struct truth_triple {
    uint16_t err, zero, rot;
};
struct truth_run {
    uint64_t cycles;
    unsigned peak, calls, err;
    struct truth_triple pairs[TRUTH_PAIRS], pending;
};
_Static_assert(TRUTH_PAIRS == 44 && TRUTH_PAIRS % TRUTH_GROUP == 0 &&
               sizeof(struct truth_triple) == 6 && JOIN_BITS < UINT16_MAX,
               "Unexpected TRUTH dimensions");
_Static_assert(TRUTH_BYTES == 30 && TRUTH_CHARS == 40 && sizeof(unsigned) == 4,
               "Unexpected TR1 format");
_Static_assert(TRUTH_OFFSET % _Alignof(struct truth_run) == 0 &&
               TRUTH_OFFSET + sizeof(struct truth_run) <= 2048 * sizeof *g_x0,
               "TRUTH scratch overflow or misalignment");

/* Comprobar tambien la direccion real antes de convertir el puntero. */
static struct truth_run *truth_storage(void)
{
    if (!g_x0 || !late_rows ||
        (unsigned char *)late_rows != (unsigned char *)g_x0 + LATE_OFFSET)
        return NULL;
    unsigned char *base = (unsigned char *)g_x0 + TRUTH_OFFSET;
    if ((uintptr_t)base % _Alignof(struct truth_run)) return NULL;
    return (struct truth_run *)(void *)base;
}

/* Un hueco o un fallo conserva los tres campos en el valor de ausencia. */
static void truth_begin(void)
{
    struct truth_run *run = truth_storage();
    if (!run) return;
    discard(run, sizeof *run);
    memset(run->pairs, 0xff, sizeof run->pairs);
    memset(&run->pending, 0xff, sizeof run->pending);
}

/* Solo componentes sistematicas de la primera lectura y bits utiles en orden MSB. */
static __attribute__((noinline)) struct truth_triple truth_count(
    const int16_t *soft, const uint8_t *payload, int n)
{
    unsigned err = 0, zero = 0, rot = 0;
    for (int i = 0; i < n; i++) {
        int sign = soft[3 * i];
        if (!sign) {
            zero++;
            continue;
        }
        int next = i + 1 == n ? 0 : i + 1;
        int bit = (payload[i >> 3] >> (7 - (i & 7))) & 1;
        int shifted = (payload[next >> 3] >> (7 - (next & 7))) & 1;
        err += (sign > 0) != bit;
        rot += (sign > 0) != shifted;
    }
    return (struct truth_triple){err, zero, rot};
}

/* El patron cruza el byte y el extremo con signos no nulos en ambos limites. */
static bool truth_self(void)
{
    const uint8_t payload[] = {0xb5, 0x2e};
    const int16_t soft[] = {
        -7, 12, -9,  -4, 12, -9,   0, 12, -9,  -5, 12, -9,
         0, 12, -9,   1, 12, -9,  -8, 12, -9,   2, 12, -9,
        -6, 12, -9,  -2, 12, -9,   9, 12, -9,  -1, 12, -9,
         4, 12, -9,   8, 12, -9,   3, 12, -9,  -3, 12, -9
    };
    _Static_assert(sizeof soft / sizeof *soft == 3 * 8 * sizeof payload, "TRUTH fixture");
    struct truth_triple t = truth_count(soft, payload, 8 * sizeof payload);
    return t.err == 2 && t.zero == 2 && t.rot == 9;
}

/* La carga aun existe aqui. La mascara original ya incluye el control negativo.
 * JOIN solo arma current si el tiempo es valido y comprueba el periodo al sumar. */
static void truth_observe(const uint8_t *payload, int len, bool prefix, bool parsed)
{
    if (!prefix || !parsed || len <= 0 || len > JOIN_BYTES - 3 ||
        phase_count <= ANCHOR_CAL || phase_count > PHASE_CAPACITY) return;
    struct truth_run *run = truth_storage();
    const int i = phase_count - 1, first = i & ~1;
    const bool second = i != first;
    const struct join_result *j = &join_rows[i];
    if (!run || !join_soft || !quality_rows || !phase_rows || join_state.current != j ||
        !j->mix || !j->trust || j->used != second || join_state.second != second) return;
    const struct phase_row *p = &phase_rows[i];
    const int k = 8 * (len + 3);
    if (!p->ok || p->veto || p->phase != 2 * p->arm + 4 * second ||
        si_used_rv != join_rv(p->phase) || join_state.k != k ||
        quality_rows[first].k != k || quality_rows[i].k != k) return;
    if (second) {
        const struct phase_row *a = &phase_rows[first];
        const struct join_result *prior = &join_rows[first];
        if (!a->ok || !a->work || !a->grant || a->crc || a->veto ||
            !prior->trust || prior->used || prior->accepted ||
            a->phase != 2 * a->arm || a->rv != join_rv(a->phase) ||
            a->arm != p->arm || p->step != 2 || p->dt <= 0) return;
    }
    uint32_t start = sdr_cycles32();
    run->pending = truth_count(join_soft, payload, k - 24);
    uint32_t cycles = sdr_cycles32() - start;
    run->calls++;
    run->cycles += cycles;
    if (cycles > run->peak) run->peak = cycles;
}

/* La marca completa distingue una pareja ausente incluso si todos sus signos son cero. */
static bool truth_missing(const struct truth_triple *t)
{
    return t->err == UINT16_MAX && t->zero == UINT16_MAX && t->rot == UINT16_MAX;
}

/* Confirmar solo despues de fijar accepted. Una segunda sola nunca aporta datos. */
static void truth_confirm(int i)
{
    if (i < ANCHOR_CAL || i >= PHASE_CAPACITY) return;
    struct truth_run *run = truth_storage();
    if (!run) return;
    const struct join_result *j = &join_rows[i];
    bool expected = j->accepted && (!(i & 1) || j->used);
    bool pending = !truth_missing(&run->pending);
    struct truth_triple *pair = &run->pairs[(i - ANCHOR_CAL) / 2];
    if (pending != expected || (pending && !truth_missing(pair))) run->err++;
    else if (pending) *pair = run->pending;
    memset(&run->pending, 0xff, sizeof run->pending);
}

/* Empaquetar solo los tres contadores de cada pareja sin relleno de estructuras. */
static bool truth_emit(const struct truth_run *run, unsigned group, unsigned round)
{
    static const char alphabet[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    uint8_t packet[TRUTH_BYTES];
    char line[TRUTH_CHARS + 1];
    packet[0] = round ? 129 : 1;
    packet[1] = group;
    for (unsigned i = 0; i < TRUTH_GROUP; i++) {
        const struct truth_triple *t = &run->pairs[group * TRUTH_GROUP + i];
        y1_le(packet + 2 + 6 * i, t->err, 2);
        y1_le(packet + 4 + 6 * i, t->zero, 2);
        y1_le(packet + 6 + 6 * i, t->rot, 2);
    }
    y1_le(packet + TRUTH_BODY, esp_rom_crc32_le(0, packet, TRUTH_BODY), 4);
    for (unsigned src = 0, dst = 0; src < TRUTH_BYTES; src += 3) {
        unsigned v = (packet[src] << 16) | (packet[src + 1] << 8) | packet[src + 2];
        line[dst++] = alphabet[v >> 18];
        line[dst++] = alphabet[(v >> 12) & 63];
        line[dst++] = alphabet[(v >> 6) & 63];
        line[dst++] = alphabet[v & 63];
    }
    line[TRUTH_CHARS] = 0;
    bool ok = printf("TR1 %s\n", line) == TRUTH_CHARS + 5;
    discard(packet, sizeof packet);
    discard(line, sizeof line);
    return ok;
}

/* La autoprueba y el transporte quedan fuera del intervalo de las capturas. */
static void truth_report(void)
{
    struct truth_run *run = truth_storage();
    unsigned self = truth_self();
    unsigned count = 0, err = 0;
    if (run && phase_count == PHASE_CAPACITY && phase_rows && anchor_run &&
        quality_rows == anchor_run->rows && !join_soft) {
        count = TRUTH_PAIRS;
        err = run->err + !truth_missing(&run->pending);
        unsigned observed = 0;
        for (unsigned i = 0; i < TRUTH_PAIRS; i++)
            observed += !truth_missing(&run->pairs[i]);
        if (observed != run->calls) err++;
        for (unsigned round = 0; round < 2; round++) {
            for (unsigned group = 0; group < TRUTH_PAIRS / TRUTH_GROUP; group++) {
                if (!truth_emit(run, group, round)) err++;
                vTaskDelay(1);
            }
        }
    } else if (phase_count || late_rows) err++;
    printf("TR1END count=%u err=%u calls=%u cycles=%" PRIu64 " peak=%u self=%u\n",
           count, err, run ? run->calls : 0U, run ? run->cycles : UINT64_C(0),
           run ? run->peak : 0U, self);
    if (run) discard(run, sizeof *run);
}
