/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Las primeras dieciseis parejas tambien cubren los recortes de calibracion. */
enum {
    G1_COUNT = (PHASE_CAPACITY - ANCHOR_CAL) / 2,
    G1_BYTES = 69, G1_BODY = G1_BYTES - 4, G1_CHARS = G1_BYTES / 3 * 4
};
_Static_assert(G1_COUNT == 48 && 2 * G1_COUNT == PHASE_CAPACITY - ANCHOR_CAL &&
               Y1_BODY == 101 && G1_BODY == 8 + 2 * sizeof(struct gain_row) + 1 &&
               G1_BYTES % 3 == 0 && G1_CHARS == 92, "G1 layout");

/* Conservar el patron de bits de cada flotante al serializar y comprobar. */
static uint32_t gain_bits(float value)
{
    uint32_t raw;
    memcpy(&raw, &value, sizeof raw);
    return raw;
}

/* Una bandera de cola exige al menos un suceso. Sin ella todos deben caber fuera. */
static bool gain_capacity(unsigned count, bool tail, int outside)
{
    return tail ? count != 0 : count <= (unsigned)outside;
}

/* Comprobacion independiente tras la ultima lectura, sin modificar Y1. */
static bool gain_valid(int i, const struct gain_row *r)
{
    const struct quality_saved *q = &quality_rows[i];
    const struct smooth_row *m = &anchor_run->smooth[i];
    bool grant = phase_rows[i].grant;
    if (grant != join_rows[i].trust) return false;
    int e = q->n0 + q->n1;
    if (grant && (q->invalid || q->nr <= 0 || q->n0 <= 0 || q->n1 <= 0 ||
                  m->err || m->zero > e)) return false;
    if (i < ANCHOR_CAL) return grant ? anchor_run->clips[i] <= e - m->zero :
                                      anchor_run->clips[i] == 0;
    unsigned plan = gain_plan(i, join_inverse);
    if (!grant) {
        const struct gain_row empty = {.flags = (uint16_t)plan};
        return !memcmp(r, &empty, sizeof empty);
    }
    int n = 16 * q->nr, outside = e - 4 * n;
    int lost = r->added + r->zero_u - r->zero_w;
    unsigned active = plan | GAIN_PRESENT | (plan ? GAIN_APPLIED : 0);
    if ((r->flags & (GAIN_PLAN | GAIN_PRESENT | GAIN_APPLIED | GAIN_ERROR)) != active ||
        (r->flags & ~GAIN_MASK) || outside < 0 ||
        r->zero_u + r->clip_u > e || r->zero_w + r->clip_w > e ||
        r->added > r->zero_w || r->added > e - r->zero_u ||
        lost < 0 || lost > r->zero_u || lost > e - r->zero_w ||
        (plan ? r->zero_w : r->zero_u) != m->zero ||
        !gain_capacity(r->clip_u, r->flags & GAIN_CLIP_U, outside) ||
        !gain_capacity(r->clip_w, r->flags & GAIN_CLIP_W, outside) ||
        !gain_capacity(r->added, r->flags & GAIN_NEW, outside)) return false;
    int t = late_rows[i].t11b;
    double high = 10000.0 * (n - !!(r->flags & GAIN_NULL)) / n;
    if (r->projection < -10000 || r->projection > 10000 ||
        r->projection < -t - 1 || r->projection > t + 1 ||
        r->concentration < 10000.0 / n - 0.55 || r->concentration > high + 0.55 ||
        gain_bits(r->initial) >= 0x7f800000U || gain_bits(r->final) >= 0x7f800000U ||
        !gain_bits(r->initial) || !gain_bits(r->final)) return false;
    return r->flags & GAIN_DEFINED ?
           gain_bits(r->ratio) < 0x7f800000U && r->ratio <= n : !gain_bits(r->ratio);
}

/* Enumerar todos los campos. Nunca enviar relleno, canales ni muestras. */
static void gain_pack(uint8_t *out, const struct gain_row *r)
{
    const uint16_t words[] = {r->flags, r->zero_u, r->clip_u, r->zero_w, r->clip_w,
                              r->added, r->concentration, (uint16_t)r->projection};
    for (unsigned k = 0; k < sizeof words / sizeof *words; k++)
        y1_le(out + 2 * k, words[k], 2);
    y1_le(out + 16, gain_bits(r->initial), 4);
    y1_le(out + 20, gain_bits(r->final), 4);
    y1_le(out + 24, gain_bits(r->ratio), 4);
}

/* Encadenar primero las dos rondas de la pareja y luego las de su calibracion. */
static bool gain_emit(unsigned pair, unsigned round)
{
    if (pair >= G1_COUNT || round > 1) return false;
    static const char alphabet[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    uint8_t packet[G1_BYTES] = {0}, y1[Y1_BYTES];
    char line[G1_CHARS + 1];
    uint32_t link = 0;
    bool ok = true;
    packet[0] = round ? 129 : 1;
    packet[1] = pair;
    packet[2] = phase_mode;
    packet[3] = join_inverse;
    bool calibrate = pair < 2 * ANCHOR_CAL;
    for (unsigned k = 0; k < (calibrate ? 6U : 4U); k++) {
        unsigned i = k < 4 ? ANCHOR_CAL + 2 * pair + (k & 1U) : pair / 2;
        if (!y1_pack(y1, i, k < 4 ? k / 2 : k - 4)) {
            ok = false;
            break;
        }
        link = esp_rom_crc32_le(link, y1, Y1_BODY);
    }
    if (ok) {
        y1_le(packet + 4, link, 4);
        for (unsigned k = 0; k < 2; k++)
            gain_pack(packet + 8 + sizeof(struct gain_row) * k, &anchor_run->gains[2 * pair + k]);
        if (calibrate) packet[64] = (uint8_t)(anchor_run->clips[pair / 2] >> (8 * (pair & 1U)));
        y1_le(packet + G1_BODY, esp_rom_crc32_le(0, packet, G1_BODY), 4);
        for (unsigned src = 0, dst = 0; src < G1_BYTES; src += 3) {
            unsigned v = (packet[src] << 16) | (packet[src + 1] << 8) | packet[src + 2];
            line[dst++] = alphabet[v >> 18];
            line[dst++] = alphabet[(v >> 12) & 63];
            line[dst++] = alphabet[(v >> 6) & 63];
            line[dst++] = alphabet[v & 63];
        }
        line[G1_CHARS] = 0;
        ok = printf("G1 %s\n", line) == G1_CHARS + 4;
    }
    discard(line, sizeof line);
    discard(packet, sizeof packet);
    discard(y1, sizeof y1);
    return ok;
}

/* Un error queda registrado aunque se logren emitir ambas copias. */
static void gain_report(void)
{
    unsigned errors = 0, count = 0;
    if (phase_count == PHASE_CAPACITY && (phase_mode == 2 || phase_mode == 3) &&
        (unsigned)join_inverse <= 1 && phase_rows && anchor_run && late_rows &&
        quality_rows == anchor_run->rows && !anchor_run->transport_error && !quality_current) {
        count = G1_COUNT;
        for (int i = 0; i < PHASE_CAPACITY; i++) {
            struct gain_row *row = i < ANCHOR_CAL ? NULL : &anchor_run->gains[i - ANCHOR_CAL];
            if (!gain_valid(i, row)) {
                if (row) row->flags |= GAIN_ERROR;
                errors++;
            }
        }
        for (unsigned round = 0; round < 2; round++)
            for (unsigned pair = 0; pair < count; pair++) {
                if (!gain_emit(pair, round)) errors++;
                vTaskDelay(1);
            }
    } else errors++;
    printf("G1END count=%u err=%u\n", count, errors);
}
