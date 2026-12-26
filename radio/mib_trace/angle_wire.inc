/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Una pareja por paquete. El enlace cubre cuatro cuerpos Y1 sin sus CRC. */
enum {
    AG1_COUNT = (PHASE_CAPACITY - ANCHOR_CAL) / 2,
    AG1_BYTES = 60, AG1_BODY = AG1_BYTES - 4, AG1_CHARS = AG1_BYTES / 3 * 4
};
_Static_assert(AG1_COUNT == 48 && 2 * AG1_COUNT == PHASE_CAPACITY - ANCHOR_CAL &&
               Y1_BODY == 101 && AG1_BODY == 8 + 8 * AG_PAIRS &&
               AG1_BYTES % 3 == 0 && AG1_CHARS == 80, "AG1 layout");

/* Verificar al final del barrido. No introducir trigonometria en la captura. */
static bool angle_valid(int i, const struct angle_row *row)
{
    if (!phase_rows[i].grant) {
        if (row->mask) return false;
        for (unsigned j = 0; j < 2 * AG_PAIRS; j++)
            if (row->pq[j]) return false;
        return true;
    }
    if (row->mask != AG_COMPLETE) return false;
    const struct quality_saved *q = &quality_rows[i];
    const struct late_row *l = &late_rows[i];
    const int t[] = {q->t01, anchor_run->smooth[i].t01, l->t23a, l->t23b, l->t11a, l->t11b};
    _Static_assert(sizeof t / sizeof *t == AG_PAIRS, "AG1 coherence count");
    for (unsigned j = 0; j < AG_PAIRS; j++) {
        int x = row->pq[2 * j], y = row->pq[2 * j + 1];
        if (x < -10000 || x > 10000 || y < -10000 || y > 10000 ||
            t[j] < 0 || t[j] > 10000 || fabs(hypot(x, y) - t[j]) > 1.25) return false;
    }
    double a = q->angle / 1000.0;
    return hypot(row->pq[0] - t[0] * cos(a), row->pq[1] - t[0] * sin(a))
           <= 1.25 + 0.00051 * t[0];
}

/* Las dos versiones solo difieren en el primer octeto y el CRC exterior. */
static bool angle_emit(unsigned pair, unsigned round)
{
    if (pair >= AG1_COUNT || round > 1) return false;
    static const char alphabet[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    uint8_t packet[AG1_BYTES] = {0}, y1[Y1_BYTES];
    char line[AG1_CHARS + 1];
    bool ok = true;
    uint32_t link = 0;
    packet[0] = round ? 129 : 1;
    packet[1] = pair;
    packet[2] = phase_mode;
    for (unsigned k = 0; k < 4; k++) {
        if (!y1_pack(y1, ANCHOR_CAL + 2 * pair + (k & 1U), k / 2)) {
            ok = false;
            break;
        }
        link = esp_rom_crc32_le(link, y1, Y1_BODY);
    }
    if (ok) {
        y1_le(packet + 4, link, 4);
        for (unsigned k = 0; k < 2; k++) {
            const struct angle_row *row = &anchor_run->angles[2 * pair + k];
            unsigned state = !row->mask ? 0 : row->mask == AG_COMPLETE ? 1 : 2;
            packet[3] |= state << (2 * k);
            if (state == 1)
                for (unsigned j = 0; j < 2 * AG_PAIRS; j++)
                    y1_le(packet + 8 + 4 * AG_PAIRS * k + 2 * j, row->pq[j], 2);
        }
        y1_le(packet + AG1_BODY, esp_rom_crc32_le(0, packet, AG1_BODY), 4);
        for (unsigned src = 0, dst = 0; src < AG1_BYTES; src += 3) {
            unsigned v = (packet[src] << 16) | (packet[src + 1] << 8) | packet[src + 2];
            line[dst++] = alphabet[v >> 18];
            line[dst++] = alphabet[(v >> 12) & 63];
            line[dst++] = alphabet[(v >> 6) & 63];
            line[dst++] = alphabet[v & 63];
        }
        line[AG1_CHARS] = 0;
        ok = printf("AG1 %s\n", line) == AG1_CHARS + 5;
    }
    discard(line, sizeof line);
    discard(packet, sizeof packet);
    discard(y1, sizeof y1);
    return ok;
}

/* Cada fallo de observacion se cuenta una sola vez y nunca altera Y1. */
static void angle_report(void)
{
    unsigned errors = 0, count = 0;
    if (phase_count == PHASE_CAPACITY && (phase_mode == 2 || phase_mode == 3) &&
        phase_rows && anchor_run && late_rows && quality_rows == anchor_run->rows &&
        !anchor_run->transport_error && !quality_current) {
        count = AG1_COUNT;
        for (int i = ANCHOR_CAL; i < PHASE_CAPACITY; i++) {
            struct angle_row *row = &anchor_run->angles[i - ANCHOR_CAL];
            if (!angle_valid(i, row)) {
                discard(row, sizeof *row);
                row->mask = AG_ERROR;
                errors++;
            }
        }
        for (unsigned round = 0; round < 2; round++)
            for (unsigned pair = 0; pair < count; pair++) {
                if (!angle_emit(pair, round)) errors++;
                vTaskDelay(1);
            }
    } else {
        errors++;
    }
    printf("AG1END count=%u err=%u\n", count, errors);
}
