/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* F1 enlaza los tres C1 y lleva seis lecturas por cada ruta. */
enum { F1_ROWS = 6, F1_COUNT = TWIN_SLOTS / F1_ROWS, F1_PARENTS = 3,
       PRISM_F1_BODY = 80, PRISM_F1_BYTES = 84, PRISM_F1_CHARS = 112 };
_Static_assert(F1_COUNT == 16 && F1_COUNT * F1_PARENTS == C1_COUNT &&
               C1_BODY == 68 && C1_BYTES == 72 && C1_CHARS == 96 &&
               PRISM_F1_BODY == 8 + F1_ROWS * PRISM_ROW &&
               PRISM_F1_BYTES == PRISM_F1_BODY + 4,
               "PRISM formato F1");

/* Revisar ambas rutas incluso cuando falta una asignacion de SI. */
static bool prism_pair_valid(int t)
{
    if ((unsigned)t >= TWIN_SLOTS || !prism_active || prism_fault) return false;
    const unsigned char *x = prism_slot(t, 0), *y = prism_slot(t, 1);
    if (!x || !y) return false;
    const int i = t + ANCHOR_CAL;
    const struct phase_row *ph = &phase_rows[i];
    const struct coast_row *row = &anchor_run->coast[t];
    const int a = quality_rows[i].cfi, b = row->cfi;
    if (!ph->work || !ph->ok || ph->offset < 0 || ph->offset > 40 * us ||
        ph->grant != !!a || !!(twin_data()->state[t] >> 4) != !!b ||
        !prism_valid(x, a) || !prism_valid(y, b)) return false;
    const int start = (int)((8 * ph->offset + 62) / 125) + ph->cp;
    return start != row->start || !memcmp(x, y, PRISM_MEASURE_BYTES);
}

/* Codificar una lectura como 48 bits y copiar sin accesos desalineados. */
static bool prism_emit(unsigned group, unsigned round, uint32_t link)
{
    if (group >= F1_COUNT || round > 1 || !prism_active || prism_fault) return false;
    static const char alphabet[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    uint8_t packet[PRISM_F1_BYTES] = {round ? 133 : 5, group, phase_mode, join_inverse};
    char line[PRISM_F1_CHARS + 1];
    y1_le(packet + 4, link, 4);
    const size_t offset = (size_t)group * F1_ROWS * PRISM_ROW;
    const unsigned char *rows = prism_slice(offset, F1_ROWS * PRISM_ROW);
    if (!rows) return false;
    memcpy(packet + 8, rows, F1_ROWS * PRISM_ROW);
    y1_le(packet + PRISM_F1_BODY,
          esp_rom_crc32_le(0, packet, PRISM_F1_BODY), 4);
    for (unsigned src = 0, dst = 0; src < PRISM_F1_BYTES; src += 3) {
        const unsigned v = (packet[src] << 16) | (packet[src + 1] << 8) | packet[src + 2];
        line[dst++] = alphabet[v >> 18];
        line[dst++] = alphabet[(v >> 12) & 63];
        line[dst++] = alphabet[(v >> 6) & 63];
        line[dst++] = alphabet[v & 63];
    }
    line[PRISM_F1_CHARS] = 0;
    const bool ok = printf("F1 %s\n", line) == PRISM_F1_CHARS + 4;
    discard(line, sizeof line);
    discard(packet, sizeof packet);
    return ok;
}

/* Mantener cierre y limpieza aunque cualquier fila invalide la serie. */
static void prism_report(const uint32_t links[2][F1_COUNT], unsigned parents, unsigned errors)
{
    unsigned count = 0;
    if (prism_fault || focal_attempt.state) errors++;
    if (parents == C1_COUNT) {
        count = F1_COUNT;
        for (int t = 0; t < TWIN_SLOTS; t++)
            if (!prism_pair_valid(t)) errors++;
        for (unsigned round = 0; round < 2; round++)
            for (unsigned group = 0; group < count; group++) {
                if (!prism_emit(group, round, links[round][group])) errors++;
                vTaskDelay(PACED_TICKS);
            }
    } else errors++;
    printf("F1END count=%u err=%u\n", count, errors);
    vTaskDelay(PACED_TICKS);
    prism_clear();
}
