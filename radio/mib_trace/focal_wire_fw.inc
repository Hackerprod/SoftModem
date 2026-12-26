/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Cada enlace acumula los tres cuerpos C1 reales de su grupo y su ronda. */
enum { F1_ROWS = 6, F1_COUNT = TWIN_SLOTS / F1_ROWS, F1_PARENTS = F1_ROWS / 2 };
_Static_assert(F1_COUNT == 16 && F1_COUNT * F1_PARENTS == C1_COUNT &&
               C1_BODY == 8 + F1_ROWS * sizeof focal_points[0] &&
               C1_BYTES == 72 && C1_CHARS == 96, "FOCAL formato F1");

/* Volver a cotejar las decisiones al cierre, incluida la identidad sin SI. */
static bool focal_pair_valid(int t)
{
    if ((unsigned)t >= TWIN_SLOTS) return false;
    const int i = t + ANCHOR_CAL;
    const struct phase_row *ph = &phase_rows[i];
    const struct coast_row *row = &anchor_run->coast[t];
    const int a = quality_rows[i].cfi, b = row->cfi;
    const uint8_t *x = focal_points[t][0], *y = focal_points[t][1];
    if (!ph->work || !ph->ok || ph->offset < 0 || ph->offset > 40 * us ||
        ph->grant != !!a || !!(twin_data()->state[t] >> 4) != !!b ||
        !focal_valid(x, a) || !focal_valid(y, b)) return false;
    const int start = (int)((8 * ph->offset + 62) / 125) + ph->cp;
    return start != row->start || !memcmp(x, y, FOCAL_BYTES);
}

/* Codificar solo los octetos declarados. Ninguna lectura requiere acceso no alineado. */
static bool focal_emit(unsigned group, unsigned round, uint32_t link)
{
    if (group >= F1_COUNT || round > 1) return false;
    static const char alphabet[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    uint8_t packet[C1_BYTES] = {round ? 132 : 4, group, phase_mode, join_inverse};
    char line[C1_CHARS + 1];
    y1_le(packet + 4, link, 4);
    for (unsigned k = 0; k < F1_ROWS; k++) {
        const unsigned t = group * F1_ROWS + k;
        memcpy(packet + 8 + k * sizeof focal_points[t], focal_points[t], sizeof focal_points[t]);
    }
    y1_le(packet + C1_BODY, esp_rom_crc32_le(0, packet, C1_BODY), 4);
    for (unsigned src = 0, dst = 0; src < C1_BYTES; src += 3) {
        unsigned v = (packet[src] << 16) | (packet[src + 1] << 8) | packet[src + 2];
        line[dst++] = alphabet[v >> 18];
        line[dst++] = alphabet[(v >> 12) & 63];
        line[dst++] = alphabet[(v >> 6) & 63];
        line[dst++] = alphabet[v & 63];
    }
    line[C1_CHARS] = 0;
    const bool ok = printf("F1 %s\n", line) == C1_CHARS + 4;
    discard(line, sizeof line);
    discard(packet, sizeof packet);
    return ok;
}

/* Mantener la posicion incluso si falla una escritura. No reintentar. */
static void focal_report(const uint32_t links[2][F1_COUNT], unsigned parents, unsigned errors)
{
    unsigned count = 0;
    if (focal_fault || focal_attempt.state) errors++;
    if (parents == C1_COUNT) {
        count = F1_COUNT;
        for (int t = 0; t < TWIN_SLOTS; t++)
            if (!focal_pair_valid(t)) errors++;
        for (unsigned round = 0; round < 2; round++)
            for (unsigned group = 0; group < count; group++) {
                if (!focal_emit(group, round, links[round][group])) errors++;
                vTaskDelay(PACED_TICKS);
            }
    } else errors++;
    printf("F1END count=%u err=%u\n", count, errors);
    vTaskDelay(PACED_TICKS);
    focal_clear();
}
