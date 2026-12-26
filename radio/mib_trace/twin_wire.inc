/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Un enlace cubre las cuatro filas Y1 y, cuando corresponde, la calibracion. */
enum {
    T1_COUNT = TWIN_SLOTS / 2, T1_BYTES = 72, T1_BODY = T1_BYTES - 4,
    T1_CHARS = T1_BYTES / 3 * 4
};
_Static_assert(T1_COUNT == 48 && 2 * T1_COUNT == TWIN_SLOTS &&
               Y1_BODY == 101 && T1_BODY == 8 + 2 * sizeof(struct gain_row) + 4 &&
               T1_BYTES % 3 == 0 && T1_CHARS == 96, "TWIN formato T1");

/* Verificar el estado de la primaria junto con el control de mascara y
 * el plan de cada posicion. Los estados de error no se cuentan como radio. */
static bool twin_valid(int i, const struct gain_row *r)
{
    const struct twin_storage *data = twin_data();
    const struct phase_row *ph = &phase_rows[i];
    const struct join_result *j = &join_rows[i];
    const bool cal = i < ANCHOR_CAL;
    const int phase = 2 * (phase_mode - 2) + 4 * (i & 1);
    if (!ph->ok || !ph->work || ph->arm != phase_mode - 2 || ph->phase != phase ||
        ph->rv != (ph->grant ? join_rv(phase) : -1) || ph->veto ||
        ph->step != (i == 0 ? 0 : cal ? 2 : 6) || (i ? ph->dt <= 0 : ph->dt != 0) ||
        j->mix != cal || (j->used && (!cal || !(i & 1) || !ph->grant)) ||
        ph->crc != ph->uper || ph->crc != j->accepted || !gain_valid(i, r))
        return false;
    const int t = cal ? 0 : i - ANCHOR_CAL;
    const unsigned state = cal ? data->calibration[i] : data->state[t];
    const bool equal = !cal && ((data->equal[t / 8] >> (t % 8)) & 1U);
    if (!ph->grant) return !ph->crc && !state && !equal;
    const unsigned a = state & 15U, b = state >> 4;
    if (!a || a > TWIN_END || ph->crc != (a < TWIN_END)) return false;
    if (cal) return !b;
    if (!b || b > TWIN_END) return false;

    const bool control = twin_control(i), crc2 = b < TWIN_END;
    const bool compare = equal || control || (ph->crc && crc2);
    return !!(r->flags & TWIN_PREFIX) == ph->crc &&
           !!(r->flags & TWIN_PREFIX2) == crc2 &&
           !!(r->flags & TWIN_UPER2) == crc2 &&
           !!(r->flags & TWIN_IDENTITY) == control &&
           !!(r->flags & TWIN_COMPARE) == compare &&
           !!(r->flags & TWIN_SAME) == compare &&
           (!control || equal) && (!equal || a == b);
}

/* Serializar los valores declarados en orden little endian, nunca un volcado
 * de memoria. Cada paquete se enlaza a ambas rondas Y1 en el mismo orden. */
static bool twin_emit(unsigned pair, unsigned round)
{
    if (pair >= T1_COUNT || round > 1) return false;
    static const char alphabet[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    const struct twin_storage *data = twin_data();
    uint8_t packet[T1_BYTES] = {0}, y1[Y1_BYTES];
    char line[T1_CHARS + 1];
    uint32_t link = 0;
    bool ok = true;
    packet[0] = round ? 130 : 2;
    packet[1] = pair;
    packet[2] = phase_mode;
    packet[3] = join_inverse;
    const bool calibrate = pair < 2 * ANCHOR_CAL;
    for (unsigned k = 0; k < (calibrate ? 6U : 4U); k++) {
        const unsigned i = k < 4 ? ANCHOR_CAL + 2 * pair + (k & 1U) : pair / 2;
        if (!y1_pack(y1, i, k < 4 ? k / 2 : k - 4)) {
            ok = false;
            break;
        }
        link = esp_rom_crc32_le(link, y1, Y1_BODY);
    }
    if (ok) {
        y1_le(packet + 4, link, 4);
        if (calibrate) {
            packet[64] = (uint8_t)(anchor_run->clips[pair / 2] >> (8 * (pair & 1U)));
            if (!(pair & 1U)) packet[67] = data->calibration[pair / 2] & 15U;
        }
        for (unsigned k = 0; k < 2; k++) {
            const unsigned t = 2 * pair + k;
            gain_pack(packet + 8 + sizeof(struct gain_row) * k, &anchor_run->gains[t]);
            packet[65 + k] = data->state[t];
            packet[67] |= ((data->equal[t / 8] >> (t % 8)) & 1U) << (4 + k);
        }
        y1_le(packet + T1_BODY, esp_rom_crc32_le(0, packet, T1_BODY), 4);
        for (unsigned src = 0, dst = 0; src < T1_BYTES; src += 3) {
            unsigned v = (packet[src] << 16) | (packet[src + 1] << 8) | packet[src + 2];
            line[dst++] = alphabet[v >> 18];
            line[dst++] = alphabet[(v >> 12) & 63];
            line[dst++] = alphabet[(v >> 6) & 63];
            line[dst++] = alphabet[v & 63];
        }
        line[T1_CHARS] = 0;
        ok = printf("T1 %s\n", line) == T1_CHARS + 4;
    }
    discard(line, sizeof line);
    discard(packet, sizeof packet);
    discard(y1, sizeof y1);
    return ok;
}

/* Preservar las filas auditables aun en una sesion vetada. Una vez reservado
 * el bloque propio no cabe volver al temporal durante el mismo barrido. */
static void twin_report(void)
{
    unsigned errors = 0, count = 0;
    if (phase_count == PHASE_CAPACITY && (phase_mode == 2 || phase_mode == 3) &&
        (unsigned)join_inverse <= 1 && phase_rows && anchor_run && g_x0 &&
        late_rows == twin_data()->late && quality_rows == anchor_run->rows &&
        !quality_current && !smooth_current && !late_current && !epoch_current &&
        !twin_active && !join_soft) {
        count = T1_COUNT;
        if (anchor_run->transport_error) errors++;
        bool owned = false;
        for (int i = 0; i < PHASE_CAPACITY; i++) {
            struct gain_row *row = i < ANCHOR_CAL ? NULL : &anchor_run->gains[i - ANCHOR_CAL];
            if (!twin_valid(i, row)) {
                if (row && phase_rows[i].grant) row->flags |= GAIN_ERROR;
                errors++;
            } else if (row && phase_rows[i].grant) {
                if (!(row->flags & TWIN_ARENA)) owned = true;
                else if (owned) errors++;
            }
        }
        for (unsigned round = 0; round < 2; round++)
            for (unsigned pair = 0; pair < count; pair++) {
                if (!twin_emit(pair, round)) errors++;
                vTaskDelay(1);
            }
    } else errors++;
    printf("T1END count=%u err=%u\n", count, errors);
}
