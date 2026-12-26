/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* La huella permanece en RAM y se borra al cerrar cada ciclo. */
struct seven_state {
    uint32_t digest;
    unsigned components, calls, assigned;
    bool active, treated, changed, bad, hashed, sealed, s8_seen, mix_applied;
};
static struct seven_state seven_state;

static uint32_t seven_hash_byte(uint32_t hash, uint8_t value)
{
    return (hash ^ value) * UINT32_C(16777619);
}
static void seven_hash_u32(uint32_t value)
{
    for (unsigned i = 0; i < 4; i++)
        seven_state.digest = seven_hash_byte(seven_state.digest, (uint8_t)(value >> (8U * i)));
}
static bool seven_float(float value, uint32_t *bits)
{
    _Static_assert(sizeof value == sizeof *bits, "SEVEN binary32");
    memcpy(bits, &value, sizeof *bits);
    return (*bits & UINT32_C(0x7f800000)) != UINT32_C(0x7f800000);
}
static void seven_hash_float(float value)
{
    uint32_t bits;
    if (!seven_float(value, &bits)) { seven_state.bad = true; return; }
    seven_hash_u32(bits);
}

/* Detectar una segunda apertura antes de reiniciar estado. */
void seven_open(bool treated)
{
    bool nested = seven_state.active;
    memset(&seven_state, 0, sizeof seven_state);
    seven_state.active = true;
    seven_state.treated = treated;
    seven_state.bad = nested;
}

/* Sembrar con la tabla inicial de canales dentro de la asignacion. */
static bool seven_seed(const struct smooth_table *table, const struct quality_row *q)
{
    if (!table || !q || q->rb < 0 || q->nr < 1 || q->nr > 50 || q->rb > 50 - q->nr)
        return false;
    seven_state.digest = UINT32_C(2166136261);
    seven_state.components = 0;
    seven_hash_u32((uint32_t)q->rb);
    seven_hash_u32((uint32_t)q->nr);
    for (unsigned port = 0; port < 4; port++)
        for (int i = 2 * q->rb; i < 2 * (q->rb + q->nr); i++) {
            uint32_t re, im;
            if (!seven_float(crealf(table->h[port][i]), &re) ||
                !seven_float(cimagf(table->h[port][i]), &im)) return false;
            seven_hash_u32(re);
            seven_hash_u32(im);
        }
    seven_state.hashed = true;
    return true;
}

/* Medir primero T01; despues mezclar pilotos s7 solo dentro de la asignacion. */
static bool seven_mix_s7(cplxf (*filtered)[NCRS], const struct quality_row *q,
                         const cplxf *grid, const cplxf *ref, const int *k)
{
    if (!seven_state.active || !seven_state.treated) return true;
    if (seven_state.mix_applied || !filtered || !q || !grid || !ref || !k) {
        seven_state.bad = true;
        return false;
    }
    const int first = 2 * q->rb, end = 2 * (q->rb + q->nr);
    const int u = PCI % 6, v = (PCI + 3) % 6;
    for (int port = 0; port < 2; port++) {
        const int shift = port ? v - u : 0;
        for (int i = first; i < end; i++) {
            cplxf pilot = grid_at(grid, k[i] + shift) * conjf(ref[i]);
            cplxf prior = filtered[port][i];
            cplxf mixed = 0.5f * prior + 0.5f * pilot;
            if (!epoch_finite(pilot) || !epoch_finite(mixed)) {
                seven_state.bad = true;
                return false;
            }
            if (crealf(mixed) != crealf(prior) || cimagf(mixed) != cimagf(prior))
                seven_state.changed = true;
            filtered[port][i] = mixed;
        }
    }
    seven_state.mix_applied = true;
    return true;
}

/* Renovar solo x en s8, despues de epoch_refresh que actualiza y. */
static bool seven_refresh_x(struct smooth_table *table, const struct quality_row *q)
{
    if (!seven_state.active) return true;
    if (seven_state.s8_seen || !table || !q) {
        seven_state.bad = true;
        return false;
    }
    seven_state.s8_seen = true;
    if (!seven_state.treated) return true;
    if (!seven_state.mix_applied) {
        seven_state.bad = true;
        return false;
    }
    for (int rb = 0; rb < q->nr; rb++) {
        const int base = 12 * (q->rb + rb);
        for (int crs = 0; crs <= 1; crs++) {
            struct smooth_dual *pairs = crs ? table->prb[rb].crs : table->prb[rb].data;
            const int stride = crs ? 3 : 2;
            for (int j = 0; j < 12 / stride; j++) {
                int a = base + j * stride, b = a + stride - 1;
                if (crs && a % 3 == PCI % 3) a++;
                if (crs && b % 3 == PCI % 3) b--;
                const int port = j & 1;
                const int off = port ? (PCI + 3) % 6 : PCI % 6;
                struct smooth_pair *p = &pairs[j].b;
                p->x = crs_interp(table->h[port], off, a) +
                       crs_interp(table->h[port], off, b);
                if (!smooth_gain(p)) {
                    seven_state.bad = true;
                    return false;
                }
            }
        }
    }
    return true;
}

/* Cerrar siempre limpia el testigo para aislar los ensayos. */
bool seven_close(struct seven_witness *result, bool grant)
{
    struct seven_witness value = {0};
    bool ok = seven_state.active && !seven_state.bad;
    if (!grant) ok = ok && seven_state.calls <= 1 && seven_state.assigned == 0;
    if (ok && grant && seven_state.calls == 1 && seven_state.assigned == 1 &&
        seven_state.hashed && seven_state.components && seven_state.sealed &&
        seven_state.s8_seen && (!seven_state.treated || seven_state.mix_applied)) {
        value.digest = seven_state.digest;
        value.components = seven_state.components;
        value.status = seven_state.treated ? (seven_state.changed ? 3U : 2U) : 1U;
    } else if (grant) ok = false;
    if (result) *result = value;
    memset(&seven_state, 0, sizeof seven_state);
    return ok;
}
