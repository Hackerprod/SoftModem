/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Cada sondeo ocupa un banco de adquisicion con dos fases independientes. */
enum { PROBE_DEC = 40, PROBE_HALF = PROBE_DEC / 2, PROBE_FLOATS = 1024,
       PROBE_TAPS = 2 * PROBE_DEC - 1 };
_Static_assert(2 * PROBE_FLOATS <= 2048, "Probe bank overflow");
_Static_assert(2 * (1 + (burst_n - PROBE_TAPS) / PROBE_DEC) <= PROBE_FLOATS,
               "Probe phase overflow");
_Static_assert(burst_n >= PROBE_HALF + PROBE_TAPS + (CS_PSS_LEN - 1) * PROBE_DEC,
               "Incomplete PSS window");

/* Solo estos agregados sobreviven a la entrada en read_mib. */
struct probe_phase {
    int peak, alt, sss, second;
    int16_t n, lag;
    bool hit, same, half, norm, strong, err;
};
struct probe_bank {
    uint64_t step;
    int32_t dt;
    uint8_t sf;
    bool ok;
    struct probe_phase phase[2];
};
struct probe_run {
    struct probe_bank bank[2];
    unsigned ticks;
};
_Static_assert(sizeof(struct probe_run) <= 192, "Probe stack budget");

/* Redondear solo al publicar. Un resultado imposible invalida esa fase. */
static int probe_score(struct probe_phase *row, float value)
{
    if (!isfinite(value) || value < 0.0f || value > 1.0f) {
        row->err = true;
        return 0;
    }
    return (int)lround((double)value * 1000000.0);
}

/* Una ventana de longitud exacta conserva el CFO y expone un unico retardo.
 * En empate queda el primero. Las otras raices se prueban solo en ese lugar. */
static void probe_measure(struct probe_phase *row, const float *x, int offset,
                          int pci, int sf, float cfo, float original)
{
    if (offset == 0) {
        row->hit = original >= 0.25f;
        row->peak = probe_score(row, original);
    }
    if (row->n != 1 + (burst_n - offset - PROBE_TAPS) / PROBE_DEC ||
        row->n < CS_PSS_LEN || 2 * row->n > PROBE_FLOATS) {
        row->err = true;
        return;
    }
    struct pss_cand p = {.nid2 = pci % 3, .cfo_hz = cfo};
    for (int lag = 0; lag + CS_PSS_LEN <= row->n; lag++) {
        float score = cs_pss_peak(x + 2 * lag, CS_PSS_LEN, p.nid2, cfo);
        if (!isfinite(score)) row->err = true;
        else if (score > p.metric) {
            p.metric = score;
            p.pos = lag;
        }
    }
    row->lag = p.pos;
    if (offset == 0) {
        if (p.metric != original) row->err = true;
    } else {
        row->hit = p.metric >= 0.25f;
        row->peak = probe_score(row, p.metric);
    }
    float alt = 0.0f;
    for (int root = 0; root < 3; root++) {
        if (root == p.nid2) continue;
        float score = cs_pss_peak(x + 2 * p.pos, CS_PSS_LEN, root, cfo);
        if (!isfinite(score)) row->err = true;
        else if (score > alt) alt = score;
    }
    row->alt = probe_score(row, alt);

    /* Una SSS ausente deja todos los indicadores en cero incluso en SF0. */
    struct sss_hit h;
    sss_detect(x, row->n, &p, &h);
    row->sss = probe_score(row, h.metric);
    row->second = probe_score(row, h.second);
    if (h.metric > 0.0f) {
        row->same = h.nid1 == pci / 3;
        row->half = h.sf == sf;
        row->norm = h.layout == CS_FDD_NORMAL;
        row->strong = row->norm && h.metric >= CS_SSS_MIN && h.metric >= 1.8f * h.second;
    }
    discard(&h, sizeof(h));
    discard(&p, sizeof(p));
}

/* Dos ventanas solicitadas una sola vez. Solo la fase cero abre la puerta. */
static void real_cell(struct stats *s, const struct group *g, float cfo,
                      bool first5, struct probe_run *run)
{
    const uint64_t origin = g->origin + 104000U - 150 * us;
    const double period = 5 * ms * (1.0 + s->ppb * 1e-9);
    uint64_t earliest = 0;
    float original[2] = {0};
    for (int k = 0; k < 2; k++) {
        struct probe_bank *bank = &run->bank[k];
        bool want5 = first5 ^ k;
        bank->sf = want5 ? 5 : 0;
        uint64_t at = projected_at(origin, 5 * ms, s->ppb, earliest, &bank->step), t;
        /* Ajustar la paridad antes de redondear sobre la misma rejilla corregida. */
        if ((bank->step & 1U) != (unsigned)want5) {
            bank->step++;
            at = origin + (uint64_t)llround(bank->step * period);
        }
        earliest = bank->step + 1;
        unsigned age = (unsigned)((at - g->origin) / ms);
        if (k == 0) s->age_ms = age;
        else s->probe2_ms = age;
        struct esp_sdr_rx_burst b;
        if (!capture(s, at, true, &b, &t)) continue;
        s->probes++;
        float *x = k ? g_x1 : g_x0;
        int n = cs_decimate_by(b.words, burst_n, 40, 0, x);
        float peak = cs_pss_peak(x, n, g->pci % 3, cfo);
        if (peak >= 0.25f) s->passes++;

        /* Decimar la segunda fase antes de que la captura siguiente pise el banco. */
        uint32_t start = sdr_cycles32();
        original[k] = peak;
        bank->ok = true;
        int64_t dt = (int64_t)t - (int64_t)at;
        if (dt < INT32_MIN || dt > INT32_MAX)
            bank->phase[0].err = bank->phase[1].err = true;
        else bank->dt = (int32_t)dt;
        bank->phase[0].n = n;
        bank->phase[1].n = cs_decimate_by(b.words, burst_n, PROBE_DEC, PROBE_HALF,
                                          x + PROBE_FLOATS);
        run->ticks += sdr_cycles32() - start;
    }

    /* Medir el coste adicional sin incluir esperas ni los picos de la puerta. */
    uint32_t start = sdr_cycles32();
    for (int k = 0; k < 2; k++) {
        struct probe_bank *bank = &run->bank[k];
        if (!bank->ok) continue;
        const float *x = k ? g_x1 : g_x0;
        for (int j = 0; j < 2; j++)
            probe_measure(&bank->phase[j], x + j * PROBE_FLOATS, j * PROBE_HALF,
                          g->pci, bank->sf, cfo, original[k]);
    }
    discard(original, sizeof(original));
    discard(g_x0, 2 * PROBE_FLOATS * sizeof *g_x0);
    discard(g_x1, 2 * PROBE_FLOATS * sizeof *g_x1);
    run->ticks += sdr_cycles32() - start;
}

/* Publicar tras el ultimo barrido sin muestras ni identidades o tiempos absolutos. */
static void probe_report(const struct probe_run *run)
{
    for (int k = 0; k < 2; k++) {
        const struct probe_bank *b = &run->bank[k];
        for (int j = 0; j < 2; j++) {
            const struct probe_phase *r = &b->phase[j];
            printf("PROBE i=%d sf=%d phase=%d step=%llu ok=%d hit=%d peak=%d lag=%d "
                   "dt=%" PRId32 " n=%d alt=%d sss=%d second=%d same=%d half=%d "
                   "norm=%d strong=%d err=%d ticks=%u\n",
                   k, b->sf, j * PROBE_HALF, (unsigned long long)b->step, b->ok,
                   r->hit, r->peak, r->lag, b->dt, r->n, r->alt, r->sss, r->second,
                   r->same, r->half, r->norm, r->strong, r->err, run->ticks);
        }
    }
}
