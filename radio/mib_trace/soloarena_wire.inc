/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Cada paquete enlaza seis parejas con las doce filas Y1 de la primera ronda. */
enum {
    SO1_BYTES = 36,
    SO1_BODY = SO1_BYTES - 4, SO1_CHARS = SO1_BYTES / 3 * 4
};
_Static_assert(SO1_GROUPS == 8 && SO1_ROWS * SO1_GROUPS == SOLO_PAIRS && Y1_BODY == 101 &&
               SO1_BODY == 8 + (1 + SOLO_TICKS) * SO1_ROWS && SO1_CHARS == 48 &&
               SO1_BYTES % 3 == 0, "Formato SO1 incompatible");

/* Enlazar solo los cuerpos Y1. Cada fila con su CRC tendria residuo constante. */
static bool solo_emit(unsigned group, unsigned round)
{
    if (group >= SO1_GROUPS || round > 1 || solo_masks()[group] >= (1U << SO1_ROWS))
        return false;
    static const char alphabet[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    uint8_t packet[SO1_BYTES] = {0}, row[Y1_BYTES];
    char line[SO1_CHARS + 1];
    const unsigned first = group * SO1_ROWS;
    bool ok = true;
    uint32_t link = 0;
    packet[0] = round ? 131 : 3;
    packet[1] = group;
    packet[2] = phase_mode;
    packet[3] = solo_masks()[group];
    for (unsigned i = 0; i < 2 * SO1_ROWS; i++) {
        if (!y1_pack(row, ANCHOR_CAL + 2 * first + i, 0)) {
            ok = false;
            break;
        }
        link = esp_rom_crc32_le(link, row, Y1_BODY);
    }
    if (ok) {
        y1_le(packet + 4, link, 4);
        for (unsigned i = 0; i < SO1_ROWS; i++) {
            const unsigned pair = first + i;
            uint8_t *dst = packet + 8 + (1 + SOLO_TICKS) * i;
            dst[0] = solo_flags()[pair];
            memcpy(dst + 1, solo_times() + SOLO_TICKS * pair, SOLO_TICKS);
        }
        y1_le(packet + SO1_BODY, esp_rom_crc32_le(0, packet, SO1_BODY), 4);
        for (unsigned src = 0, dst = 0; src < SO1_BYTES; src += 3) {
            unsigned v = (packet[src] << 16) | (packet[src + 1] << 8) | packet[src + 2];
            line[dst++] = alphabet[v >> 18];
            line[dst++] = alphabet[(v >> 12) & 63];
            line[dst++] = alphabet[(v >> 6) & 63];
            line[dst++] = alphabet[v & 63];
        }
        line[SO1_CHARS] = 0;
        ok = printf("SO1 %s\n", line) == SO1_CHARS + 5;
    }
    discard(line, sizeof line);
    discard(packet, sizeof packet);
    discard(row, sizeof row);
    return ok;
}

/* No emitir grupos incompletos. Un fallo de un grupo no oculta los posteriores. */
static void solo_report(void)
{
    unsigned errors = 0, count = 0;
    if (phase_count == PHASE_CAPACITY && (phase_mode == 2 || phase_mode == 3) &&
        phase_rows && anchor_run && late_rows && quality_rows == anchor_run->rows) {
        count = SOLO_PAIRS;
        bool owned = false;
        for (unsigned pair = 0; pair < count; pair++) {
            int i = ANCHOR_CAL + 2 * pair + 1;
            const struct join_result *j = &join_rows[i];
            const bool wanted = j->used || (j->trust && solo_control(i));
            const uint8_t flags = solo_flags()[pair];
            const uint8_t *detail = solo_times() + pair * SOLO_TICKS;
            const bool temporary = (solo_masks()[pair / SO1_ROWS] >> (pair % SO1_ROWS)) & 1U;
            /* En un fallo los tres octetos son diagnostico, nunca duracion. */
            if (flags & SOLO_BAD) {
                errors++;
                continue;
            }
            const bool measured = detail[0] || detail[1] || detail[2];
            if ((flags & 15) > SOLO_EXHAUSTED || wanted != ((flags & 15) != 0) ||
                wanted != measured || (!wanted && (flags || temporary)) ||
                (temporary && owned)) errors++;
            if (wanted && !temporary) owned = true;
        }
        for (unsigned round = 0; round < 2; round++)
            for (unsigned group = 0; group < SO1_GROUPS; group++) {
                if (!solo_emit(group, round)) errors++;
                vTaskDelay(1);
            }
    } else {
        errors++;
    }
    printf("SO1END count=%u err=%u\n", count, errors);
    if (anchor_run && late_rows) solo_clear();
}
