// SPDX-License-Identifier: AGPL-3.0-or-later
// Misma plantilla para las dos fuentes. Solo se observan parejas sinteticas.
static void observe(Trace& out, const smooth_table& table, const smooth_dual& p,
                    int l, int first, int second, int pair,
                    const float *a, const float *b, bool measured)
{
    Sample& r = out.pairs.emplace_back();
    r.symbol = l;
    r.left = first;
    r.right = second;
    std::copy_n(a, 4, r.bits[0]);
    std::copy_n(b, 4, r.bits[1]);
#if TONE
    if (measured) {
        r.gain[0] = p.tone.gain;
        r.gain[1] = p.tone.gain0;
        r.gain[2] = p.tone.gain1;
        r.taps = {p.tone.xa, p.tone.xb, p.tone.ya, p.tone.yb};
    } else {
        r.gain[0] = p.calibration.a.gain;
        r.gain[1] = p.calibration.b.gain;
    }
#else
    r.gain[0] = p.a.gain;
    r.gain[1] = p.b.gain;
    // Reconstruir las cuatro entradas antes de sumar con el turno real.
    if (measured) {
        int port = pair % 2, shift = (PCI + 3 * port) % 6;
        const auto *x = table.h[port], *y = table.h[port + 2];
        r.taps = {crs_interp(x, shift, first), crs_interp(x, shift, second),
                  crs_interp(y, shift, first), crs_interp(y, shift, second)};
    }
#endif
}

// Ejecutar el recorrido de SI hasta la cuantizacion sin invocar el decodificador.
static int evaluate(const Input& input, bool measured, bool select_b, Trace& out)
{
    const int cfi = input.cfi, nprb = input.count, sc0 = 12 * input.rb, nsc = 12 * nprb;
    const int subframe = 5, E = pdsch_qpsk_bits(subframe, cfi, input.rb, nprb);
    const auto *control = &input.control;
    smooth_table storage{};
    auto *table = &storage;
#if TONE
    // C++ requiere activar el objeto correcto al escribir complejos en una union.
    auto activate = [measured](smooth_dual& item) {
        if (measured) std::construct_at(&item.tone);
        else std::construct_at(&item.calibration);
    };
    for (auto& prb : table->prb) {
        for (auto& p : prb.data) activate(p);
        for (auto& p : prb.crs) activate(p);
    }
#endif
    epoch_work state{}, *work = &state;
    quality_row q{}, *quality = &q;
    smooth_row sm{}, *smt = &sm;
    late_row row{}, *late = measured ? &row : nullptr;
    epoch_counts counters{}, *counts = measured ? &counters : nullptr;
    q.rb = input.rb;
    q.nr = nprb;
    q.cfi = cfi;
    q.invalid = 1;
    sm.b = measured;
    sm.err = 1;
    row.flags = LATE_ERR | (select_b ? LATE_B : 0) | (input.parity ? LATE_PARITY : 0);
    // ASSIGN
    // PREPARE
    quality_moments slots[2]{}, slots_b[2]{};
    epoch_tail tail{};
    bool measured_b = false, pilots_ok = false;
    int t01_b = -1, pair = 0, kidx_in = 0;
    gap_block status{}, *gap = &status;
    const int start = 0, offset[] = {0};
    srsran_sequence_state_t sq(input.seed);
    float seqblk[128];
    int seqpos = 128;
    for (int l = cfi; l < NSYM; l++) {
        // PROCESS
    // El bloque extraido cierra los bucles y termina antes del dematching.
    if (q.invalid || !measured_b) return -EDOM;
    out.d[0] = {q.d0, q.d1, row.d11a};
    out.d[1] = {sm.d0, sm.d1, row.d11b};
    out.reference = {q.f01, q.f23, q.angle, q.t01, sm.t01, row.t23a, row.t23b,
                     row.t11a, row.t11b, row.edge, row.n4, row.n8, row.n23,
                     counters.held11, counters.updates11, counters.tail16, sm.interior};
    out.n = {q.n0, q.n1, tail.a.n};
    for (int i = 0; i < 3; ++i) {
        const auto& u = i == 2 ? tail.a : slots[i];
        const auto& v = i == 2 ? tail.b : slots_b[i];
        out.sum[0][i] = {u.sum_abs, u.sum_sq};
        out.sum[1][i] = {v.sum_abs, v.sum_sq};
    }
    return 0;
}
