# SPDX-License-Identifier: AGPL-3.0-or-later
"""Banco de PC de GAIN. No usa dispositivos, capturas ni medidas de campo.

C11 ejecuta la aritmetica, el calendario y los emisores de la imagen generada.
El banco de TONE aporta el adaptador de complejos C++20 para el demapeo con
MSVC. Se inyectan rejillas y secuencias sinteticas. No prueba FFT, turbo, la
cadencia en Xtensa ni la recepcion fisica. No modifica staging ni los originales.
"""
import argparse
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from unittest.mock import patch
import zlib

from angle_firmware_test import check, packet, section
import make_gain as build
import tone_equivalence

HERE = Path(__file__).resolve().parent
NORMAL, ERRORS, EMPTY, OVER_CAL, OVER_OBS, SHORT_PRINT, PARTIAL = range(7)


def generate(root, tmp):
    """Comprobar el generador y el mismo origen de ANGLE en un directorio aislado."""
    paths = [tmp / name for name in ('dual.c', 'dual-dl.c', 'app_main.c', 'dl_rar.c')]
    a, b, c, d = paths
    for p in a, b:
        p.write_bytes((root / p.name).read_bytes())
    for flags in ([], ['-O']):
        subprocess.run([sys.executable, '-B', *flags, HERE / 'make_gain.py', *paths],
                       cwd=tmp, check=True)
        for p, expected in ((c, build.GAIN_SHA256), (d, build.GAIN_DL_SHA256)):
            data = p.read_bytes()
            check(sha256(data).hexdigest() == expected, 'Huella de salida ' + p.name)
            check(b'AG1' not in data and b'\n' not in data.replace(b'\r\n', b''), 'Restos de AG1')
    angle = root / 'angle'
    base = build.source(angle / c.name, build.make_angle.ANGLE_SHA256)
    old = build.source(angle / d.name, build.make_angle.ANGLE_DL_SHA256)
    app, dl = c.read_text(encoding='utf8'), d.read_text(encoding='utf8')
    for start, end in (('static void join_reset(', '/* Alternate balanced blocks'),
                       ('static int late_arm(', 'static void read_cfi('),
                       ('/* SPAN conserva los 80', '/* SPDX-License-Identifier'),
                       ('static void inspect_capture(', 'static bool fixture_check(')):
        check(section(base, start, end) == section(app, start, end), 'Cambio en ' + start)
    check(old[old.index('/* finalize dematch -> decoder input */'):] ==
          dl[dl.index('/* finalize dematch -> decoder input */'):], 'Cambio posterior al demapeo')
    check(section(old, 'static bool epoch_pairs(', '        row->n8 = updates;').split(
          '        struct angle_row *observer')[0] ==
          section(dl, 'static bool epoch_pairs(', '        row->n8 = updates;'), 'Cambio de pilotos')
    for p in c, d:
        print(p.name, sha256(p.read_bytes()).hexdigest(), flush=True)
    rejected = 0

    def reject(args):
        nonlocal rejected
        before = [p.read_bytes() for p in paths]
        try:
            build.stage(args)
        except ValueError:
            check(before == [p.read_bytes() for p in paths], 'Cambio tras rechazo')
            rejected += 1
            return
        raise ValueError('El generador admitio una entrada incorrecta')

    for case in ([], paths[:-1], paths + [a], [b, a, c, d], [a, b, c, c], [a, b, a, d],
                 [a, b, c, b], [a, b, tmp, d], [a, b, c, tmp / 'missing' / 'out']):
        reject(case)
    for k, p in enumerate(paths):
        alias = tmp / f'alias{k}'
        os.link(p, alias)
        reject([a, b, c, alias] if p != d else [a, b, alias, d])
    for p in a, b:
        data = p.read_bytes()
        p.write_bytes(data + b' ')
        reject(paths)
        p.write_bytes(data)
    for name in ('DUAL_SHA256', 'DUAL_DL_SHA256', 'GAIN_SHA256', 'GAIN_DL_SHA256'):
        with patch.object(build, name, '0'*64):
            reject(paths)
    original = build.fragment
    for name in ('gain_types.inc', 'gain_memory.inc', 'gain_phy.inc', 'gain_wire.inc'):
        with patch.object(build, 'fragment', lambda f: original(f) + (' ' if name == f else '')):
            reject(paths)
    print('PASS rechazos de generacion sin escritura', rejected, flush=True)
    return app, dl, old


def native(tmp, app, dl):
    """Extraer directamente la aplicacion, el calculo C11 y el prestamo entre ambos."""
    program = section(app, 'static void discard(void *data', '/* SPDX-License-Identifier')
    program += section(app, 'enum { PHASE_BLOCK = 8,', '/* Alternate balanced blocks')
    program += section(app, 'static int late_arm(int i)', 'static void read_cfi(')
    program += section(app, '/* SPAN conserva los 80', '/* Retain the existing aggregate')
    phy = section(dl, 'enum gap_index {', 'enum { COST_ACTIVE =')
    phy += section(dl, 'struct quality_moments {', '/* SPDX-License-Identifier')
    phy += section(dl, 'struct smooth_pair {', '/* Interpolar cada tono')
    phy += section(dl, 'struct gain_state {', '/* En once los canales')
    phy = '#define NCRS 100\n' + phy.replace('struct smooth_prb prb[];', 'struct smooth_prb prb[50];')
    schedule = section(app, '        const bool post_cal = i >= ANCHOR_CAL;', '        uint32_t stamp=')
    inspect = section(app, '        uint32_t begin_work=sdr_cycles32();', '\n    }\n    join_reset();')
    # Reutilizar guardas, suplantacion del reloj y CRC del banco previo.
    template = build.fragment('angle_test_transfer.inc')
    common = template[:template.index('/* Los dos sumandos')]
    common = build.once(common, '"AG1 ", 4', '"G1 ", 3')
    wrapper = section(template, 'static void one_slot(', '/* Comparar incluso')
    wrapper = build.once(wrapper, '!angle_current()', '!gain_current()')
    wrapper = build.once(wrapper, 'anchor_run->angles, sizeof anchor_run->angles',
                         'anchor_run->gains, sizeof anchor_run->gains')
    for name, data in (('application.inc', program), ('physical.inc', phy),
                       ('schedule.inc', schedule), ('inspect.inc', inspect),
                       ('test.c', common + ARITHMETIC + TRANSFER + wrapper + SWEEPS)):
        (tmp / name).write_text(data, encoding='utf8')


ARITHMETIC = r"""
/* La referencia usa dos pasadas independientes y no calcula R a partir de D. */
static void moments(int n, int kind, float scale)
{
    struct gain_row row = {0};
    struct gain_state state = {.epochs = 3, .expected = n, .seen = n};
    struct gap_block gap = {0};
    double mean = 0, pmean = 0, sum = 0, sq = 0, m2 = 0, weighted = 0;
    float x[800][4], powers[800], gains[800];
    for (int i = 0; i < n; i++) {
        bool weak = i % 2 == 0;
        float power = weak ? 0.25f : 4.0f;
        if (kind == 4 && weak) power = 0;
        if (kind == 5 && weak) power = 0.5e-9f;
        if (kind == 6) power = 1.375f;
        if (kind == 7 && i != 0) power = 0;
        powers[i] = power;
        gains[i] = power > 1e-9f ? 2.0f / power : 0;
        sum += gains[i];
        sq += (double)gains[i] * gains[i];
        pmean += power;
        for (int k = 0; k < 4; k++) {
            float y = 1;
            if (kind == 1 && weak) y = k < 2 ? 0.5f : 1.5f;
            if (kind == 2 && !weak) y = k < 2 ? 0.5f : 1.5f;
            if (kind == 3 && (i + k) % 3) y = nextafterf(1,2);
            if (kind >= 4) y = gains[i] ? 0.25f * (1 + (i + k) % 11) : 0;
            x[i][k] = (k % 2 ? -y : y) * scale;
            mean += fabs((double)x[i][k]);
        }
    }
    pmean /= n;
    mean /= 4 * n;
    for (int i = 0; i < n; i++) {
        gain_tail(&state, &row, gains[i], (float)(powers[i] / pmean), x[i]);
        for (int k = 0; k < 4; k++) {
            double d = fabs((double)x[i][k]) - mean;
            m2 += d * d;
            weighted += powers[i] * d * d;
        }
    }
    assert(gain_complete(&state, &row, &gap, n / 16, 4 * n));
    assert(row.concentration == lround(10000 * sum * sum / (n * sq)));
    assert(!!(row.flags & GAIN_NULL) == (kind == 4 || kind == 5 || kind == 7));
    assert(!!(row.flags & GAIN_DEFINED) == !!m2);
    if (m2) {
        double oracle = weighted / (pmean * m2);
        assert(fabs(row.ratio - oracle) <= 0.00001 * fmax(oracle, 1.0));
        if (kind == 1) assert(row.ratio < 1);
        if (kind == 2) assert(row.ratio > 1);
    } else assert(gain_bits(row.ratio) == 0);
    assert(!gain_complete(&state, &row, &gap, n / 16, 4 * n));
    row.flags = 0;
    assert(!gain_complete(&state, &row, &gap, n / 16, 4 * n - 1));
    gap.count[GAP_CLIPPED]++;
    assert(!gain_complete(&state, &row, &gap, n / 16, 4 * n));
    gap.count[GAP_CLIPPED]--;
    state.m2 = NAN;
    assert(!gain_complete(&state, &row, &gap, n / 16, 4 * n));
}

/* Recorrer ceros, signos, vecinos de ambos limites y pesos en sombra. */
static void arithmetic(void)
{
    const float levels[] = {0, nextafterf(0, 1), nextafterf(1, 0), 1, nextafterf(1, 2),
                            nextafterf(127, 0), 127, nextafterf(127, 128), 128};
    const float weight[] = {0, 0.5f, 1, 2};
    unsigned cases = 0;
    for (unsigned j = 0; j < sizeof levels / sizeof *levels; j++)
        for (int k = 0; k < 4; k++)
            for (int b = 0; b < 8; b++) {
                float u = b & 1 ? -levels[j] : levels[j];
                float w = (float)((double)u * weight[k]);
                bool applied = (b & 2) != 0, tail = (b & 4) != 0;
                struct gain_row row = {0};
                int flags = applied ? GAIN_PLAN | GAIN_APPLIED : 0;
                row.flags = (uint16_t)flags;
                float result = gain_quant(&row, u, weight[k], tail);
                assert(gain_bits(result) == gain_bits(applied ? w : u));
                assert(row.zero_u == (fabs(u) < 1) && row.zero_w == (fabs(w) < 1));
                assert(row.clip_u == (fabs(u) > 127) && row.clip_w == (fabs(w) > 127));
                assert(row.added == (!row.zero_u && row.zero_w));
                if (tail) flags |= 32 * row.clip_u + 64 * row.clip_w + 128 * row.added;
                assert(row.flags == flags);
                cases++;
            }
    for (int k = 0; k < 8; k++) {
        moments(32, k, 1);
        moments(96, k, 0.03125f);
        moments(800, k, 8192);
    }
    struct smooth_pair p = {.x = {0, 0}, .y = {0, 0}};
    assert(smooth_gain(&p) && p.gain == 0);
    p.x.re = 1e-5f;
    assert(smooth_gain(&p) && p.gain == 0 && gain_power(&p) > 0);
    struct gain_row row = {0};
    struct quality_pair v = {.re = -3, .left = 1, .right = 25};
    assert(gain_projection(&row, &v, 6000) && row.projection == -6000);
    assert(!gain_projection(&row, &v, 5998));
    v.right = 0;
    assert(!gain_projection(&row, &v, 10000));
    static struct smooth_table table;
    struct quality_row grant = {.rb = 22, .nr = 2, .cfi = 2};
    struct gain_state state = {0};
    assert(!gain_epoch(&state, &row, &table, &grant, 2, 0, 0));
    assert(!gain_epoch(&state, &row, &table, &grant, 4, 0, 0));
    assert(!gain_epoch(&state, &row, &table, &grant, 2, 1, 4));
    const float bad[] = {INFINITY, -INFINITY, NAN, FLT_MAX};
    for (int k = 0; k < 4; k++) {
        p.x.re = bad[k];
        assert(!smooth_gain(&p));
        table.prb[0].data[0].b = p;
        assert(!gain_epoch(&state, &row, &table, &grant, 2, 0, 0));
        for (int b = 0; b < 2; b++) {
            row.flags = b ? GAIN_PLAN | GAIN_APPLIED : 0;
            gain_quant(&row, bad[k], 2, true);
            assert(row.flags & GAIN_ERROR);
        }
    }
    assert(!gain_current() && !gain_calibration(0));
    printf("PASS C11 %u 24\n", cases);
}
"""


TRANSFER = r"""
/* El emisor usa filas sinteticas conocidas, sin celdas, muestras ni mensajes. */
static void inspect_capture(struct stats *s, const uint32_t *words, int cp, float cfo)
{
    int i = phase_count - 1;
    assert(!words && !cp && quality_current && smooth_current && !ticks);
    assert(cfo == anchor_run->hz[i] && same_bytes(quality_current, sizeof *quality_current, 0));
    assert((i >= ANCHOR_CAL) == !!late_current && !!late_current == !!epoch_current);
    struct gain_row *g = gain_current();
    assert((g != NULL) == !!late_current);
    if (g) {
        assert(!gain_calibration(1));
        assert(g->flags == gain_plan(i, join_inverse));
        assert(g == &anchor_run->gains[i - ANCHOR_CAL]);
    }
    bool grant = fault != EMPTY && (fault == ERRORS || i % 11 > 1);
    si_used_rv = grant ? join_rv(rows[i].phase) : -1;
    join_rows[i].trust = grant;
    if (!grant) return;
    s->grants++;
    bool accepted = (i + phase_mode) % 4 != 0;
    s->si_crc += accepted;
    status_counts[0] += accepted && i % 6 != 0;
    *quality_current = (struct quality_row){
        5,6,1,512,768,864,420+i,530+i,612+i,731+i,860+i,i-51,0
    };
    if ((fault == OVER_CAL && i == 4) || (fault == OVER_OBS && i == 21))
        quality_current->n0 = INT_MAX;
    smooth_current->n0 = 768;
    smooth_current->n1 = 864;
    smooth_current->zero = 10;
    if (!g) {
        assert(!gain_calibration(65536));
        assert(gain_calibration(257 + 33 * i));
        return;
    }
    g->flags |= 2 | (g->flags ? 4 : 0) | (i % 3 ? 16 : 0) | (i % 2 ? 480 : 0);
    g->zero_u = 10;
    g->clip_u = 11 + i;
    g->zero_w = 12;
    g->clip_w = 7 + i;
    g->added = 4;
    g->concentration = 5100 + i;
    g->projection = -5100 + i;
    g->initial = 0.25f * i;
    g->final = 0.5f * i;
    g->ratio = i % 3 ? i * 0.125f : 0;
    smooth_current->zero = (g->flags & GAIN_APPLIED) ? g->zero_w : g->zero_u;
    smooth_current->applied = 1;
    late_current->t11b = 6100;
    late_current->flags |= 18;
    epoch_current->held11 = 24;
    epoch_current->tail16 = 24;
}
"""


SWEEPS = r"""
/* Inyectar vetos de transporte, aritmetica, confianza y calendario. */
static void damage(void)
{
    struct gain_row *g = anchor_run->gains;
    g[0].flags ^= GAIN_PLAN;
    g[1].flags ^= GAIN_APPLIED;
    g[2].flags |= GAIN_ERROR;
    g[3].flags |= 512;
    g[4].initial = NAN;
    g[5].final = -1;
    g[6].concentration = 10001;
    g[7].projection = -6102;
    g[8].flags &= ~GAIN_DEFINED;
    g[9].ratio = 97;
    g[10].added = 13;
    g[11].added = 1;
    g[12].clip_w = 1500;
    g[13].clip_u = 0;
    g[14].flags &= ~GAIN_PRESENT;
    g[15].zero_w = 1632;
    join_rows[24].trust = 0;
    anchor_run->smooth[25].zero++;
    anchor_run->clips[6] = 1632;
}
static void sweeps(void)
{
    for (int mode = 2; mode <= 3; mode++) {
        for (join_inverse = 0; join_inverse <= 1; join_inverse++) {
            for (fault = 0; fault < RUNS; fault++) {
                setup(mode);
                int count = PHASE_CAPACITY - (fault == PARTIAL);
                for (int i = 0; i < count; i++) one_slot(i);
                if (fault == ERRORS) damage();
                assert(!ticks && !gain_emit(G1_COUNT, 0) && !gain_emit(0, 2));
                printf("RUN %d %d %d\n", mode, join_inverse, fault);
                reporting = 1;
                span_report();
                reporting = 0;
                bool blocked = fault == OVER_CAL || fault == OVER_OBS || fault == PARTIAL;
                assert(sent == (blocked ? 0 : 96));
                assert(ticks == 2 * count + sent);
                assert(!anchor_run && !late_rows && phase_rows == rows && !quality_rows && !phase_count);
                assert(same_bytes(g_x1, QUALITY_BYTES, 0) && same_bytes(rows, sizeof rows, 0));
                assert(same_bytes((unsigned char *)g_x0 + LATE_OFFSET, LATE_BYTES, 0));
                assert(same_bytes(join_rows, sizeof join_rows, 0));
                guards();
            }
        }
    }
}
int main(void)
{
    arithmetic();
    sweeps();
    return 0;
}
"""


def grid_program(tmp, old, dl):
    """Usar el adaptador complejo de TONE con el bucle y las funciones de ambas imagenes."""
    fixture = build.fragment('tone_equivalence.inc')
    program = fixture[:fixture.index('namespace boundary {')]
    program += '''
namespace prior {
#include "prior.inc"
angle_row sample;
angle_row *angle_current() { return &sample; }
}
namespace modified {
#include "modified.inc"
gain_row sample;
unsigned clipped;
gain_row *gain_current() { return &sample; }
bool gain_calibration(unsigned value) { clipped = value; return true; }
}
'''
    program += section(fixture, 'static int scenario =', '// Oraculo independiente')
    program += section(fixture, 'struct Coverage {', 'static void compare(')
    program += GRID
    program += section(fixture, 'static void report(', 'int main()')
    program += fixture[fixture.index('int main()'):]
    program = build.once(program, '    vectors();', '')
    program = build.once(program, '{21, 8}, {0, 50}',
                         '{21, 8}, {22, 6}, {27, 6}, {5, 6}, {0, 50}')
    program = build.once(program, 'PASS sintetico en MSVC.', 'PASS demapeo sintetico GAIN en MSVC.')
    for name, source in (('prior', old), ('modified', dl)):
        code = tone_equivalence.extract(source, False)
        if name == 'modified':
            # El adaptador original toma solo la primera linea de seleccion.
            # Incluir el bloque completo con la reserva y la decision de GAIN.
            start = '    const bool choose_b = late && (late->flags & LATE_B);'
            code = build.once(code, start, section(dl, start, '\n\tif (K <= 24'))
            check('gain_complete(&gs' in code and 'gain_epoch(&gs' in code and
                  'llr = gain_quant(gain' in code, 'Falta una etapa de demapeo')
        (tmp / (name + '.inc')).write_text(code, encoding='utf8')
    (tmp / 'grid.cpp').write_text(program, encoding='utf8')


GRID = r"""
// Oraculo independiente con enumeracion de tonos y momentos de dos pasadas.
// La segunda potencia reproduce tambien los redondeos de la interfaz binary32.
static double power(const Sample& s)
{
    return std::norm(wide(s.taps[0]) + wide(s.taps[1])) +
           std::norm(wide(s.taps[2]) + wide(s.taps[3]));
}
// Comprobar el redondeo en cada frontera de binary32 aun si el compilador
// del oraculo conserva precision intermedia. La ruta de firmware no cambia.
static float binary32(double value)
{
    volatile float result = static_cast<float>(value);
    return result;
}
static float power32(const Sample& s)
{
    const wide x = wide(s.taps[0]) + wide(s.taps[1]);
    const wide y = wide(s.taps[2]) + wide(s.taps[3]);
    float power = 0;
    for (double v : {x.real(), x.imag(), y.real(), y.imag()}) {
        double r = binary32(v);
        power = binary32(double(power) + binary32(r * r));
    }
    return power;
}
static void compare(const Input& input, bool measured, Coverage& count)
{
    current = 0;
    Trace baseline, u, w;
    prior::sample = {};
    modified::sample = {};
    modified::clipped = UINT32_MAX;
    require(!prior::evaluate(input, measured, measured, baseline), "ANGLE");
    require(!modified::evaluate(input, measured, measured, u), "GAIN U");
    const auto a = modified::sample;
    if (measured) {
        modified::sample = {};
        modified::sample.flags = 1;
        require(!modified::evaluate(input, true, true, w), "GAIN W");
        auto b = modified::sample;
        require((a.flags & 15) == 2 && (b.flags & 15) == 7, "decision de brazo");
        b.flags &= ~5;
        require(!std::memcmp(&a, &b, sizeof a), "sombra distinta");
        require(prior::sample.pq[10] == a.projection, "P11B");
        require(modified::clipped == UINT32_MAX, "calibracion fuera de turno");
    }
    for (const auto *s : {&u, measured ? &w : &u}) {
        require(baseline.reference == s->reference, "pilotos y renovaciones");
        require(baseline.pairs.size() == s->pairs.size(), "numero de pares");
        for (int arm = 0; arm < 2; ++arm) dispersion(baseline, arm, *s, arm);
    }
    size_t totals[3]{}, groups = 0;
    double means[3]{}, exact_sum[3]{}, sum_g = 0, sum_gg = 0, mu = 0, pmean = 0;
    for (int l = input.cfi; l < NSYM; ++l) {
        bool pilot = l == 1 || l == 4 || l == 7 || l == 8 || l == 11;
        for (int rb = input.rb; rb < input.rb + input.count; ++rb) {
            if ((l == 5 || l == 6) && rb >= 22 && rb <= 27) {
                ++count.skipped;
                continue;
            }
            int left = -1;
            for (int sc = 0; sc < 12; ++sc) {
                if (pilot && sc % 3 == PCI % 3) continue;
                int right = rb * 12 + sc;
                if (left < 0) {
                    left = right;
                    continue;
                }
                require(current < baseline.pairs.size(), "falta par");
                const auto& original = baseline.pairs[current];
                const auto& sa = u.pairs[current];
                const auto& sb = measured ? w.pairs[current] : sa;
                for (const auto *p : {&original, &sa, &sb}) {
                    require(p->symbol == l && p->left == left && p->right == right,
                            "orden de tonos y exclusiones");
                    for (int arm = 0; arm < 2; ++arm) {
                        require(exact(original.gain[arm], p->gain[arm]), "ganancia");
                        for (int k = 0; k < 4; ++k)
                            require(exact(original.bits[arm][k], p->bits[arm][k]), "ecualizacion");
                    }
                }
                int epoch = (l >= 4) + (l >= 8);
                if (measured) {
                    ++totals[epoch];
                    means[epoch] += power(original);
                    exact_sum[epoch] += power32(original);
                    if (l >= 11) {
                        ++groups;
                        double g = original.gain[1];
                        sum_g += g;
                        sum_gg += g * g;
                        pmean += power(original);
                        for (float value : original.bits[1]) mu += std::abs(double(value));
                    }
                }
                ++count.state[measured ? epoch : 0];
                ++(pilot ? count.crs : count.ordinary);
                ++current;
                left = -1;
            }
            require(left == -1, "tono suelto");
        }
    }
    require(current == baseline.pairs.size(), "sobran pares");
    if (measured) {
        require(groups == 16 * input.count && totals[2] == groups * 2, "longitud de cola");
        mu /= 4 * groups;
        pmean /= groups;
        for (int k = 0; k < 3; ++k) {
            means[k] /= totals[k];
            exact_sum[k] /= totals[k];
            require(std::abs(means[k] - exact_sum[k]) <= 1e-6 * means[k], "media en doble");
        }
        require(exact(a.initial, binary32(exact_sum[0])) && exact(a.final, binary32(exact_sum[2])),
                "medias cuantizadas");
        require(std::abs(means[2] - pmean) < 1e-12 * pmean, "media final y de cola");
    }
    std::minstd_rand signs(input.seed);
    double m2 = 0, weighted = 0;
    unsigned zu = 0, zw = 0, cu = 0, cw = 0, added = 0, tail = 0;
    for (current = 0; current < baseline.pairs.size(); ++current) {
        const auto& s = baseline.pairs[current];
        const auto& sa = u.pairs[current];
        int epoch = (s.symbol >= 4) + (s.symbol >= 8);
        float weight = measured ? binary32(double(power32(s)) / binary32(exact_sum[epoch])) : 1;
        for (int k = 0; k < 4; ++k) {
            float sign = (signs() & 1) ? -1.0f : 1.0f;
            active(sa, measured, k, sign);
            require(exact(s.llr[k], sa.llr[k]) && s.quantized[k] == sa.quantized[k],
                    "cambio de U frente a ANGLE");
            float v = binary32(double(sa.llr[k]) * weight);
            if (measured) {
                const auto& sb = w.pairs[current];
                require(exact(v, sb.llr[k]), "peso W por epoca");
                require(sb.quantized[k] == int16_t(std::clamp(v, -127.0f, 127.0f)),
                        "cuantizacion de W");
                double target = double(sa.llr[k]) * power(s) / means[epoch];
                require(std::abs(target - v) <= 2e-6 * std::max(1.0, std::abs(target)),
                        "oraculo W en doble");
            }
            bool zero = std::abs(sa.llr[k]) < 1, clip = std::abs(sa.llr[k]) > 127;
            bool z = std::abs(v) < 1, c = std::abs(v) > 127;
            zu += zero; zw += z; cu += clip; cw += c; added += !zero && z;
            if (measured && s.symbol >= 11) {
                double d = std::abs(double(s.bits[1][k])) - mu;
                m2 += d * d;
                weighted += power(s) * d * d;
                if (clip) tail |= 32;
                if (c) tail |= 64;
                if (!zero && z) tail |= 128;
                if (s.gain[1] == 0) tail |= 256;
            }
        }
    }
    if (!measured) require(modified::clipped == cu, "recortes de calibracion");
    else {
        require(a.zero_u == zu && a.zero_w == zw && a.clip_u == cu &&
                a.clip_w == cw && a.added == added, "contadores en sombra");
        require(a.flags == (18 | tail), "banderas de cola");
        require(a.concentration == std::lround(10000 * sum_g * sum_g / (groups * sum_gg)), "C");
        double expected = weighted / (pmean * m2);
        require(std::abs(a.ratio - expected) <= 1e-5 * std::max(1.0, expected), "R");
    }
    count.zero += zu;
    count.clipped += cu;
    count.pairs += current;
    ++count.grants;
}
"""


def compile_run(tmp, bits, asan):
    """Compilar con avisos como errores, aritmetica estricta y sin limite de tiempo."""
    finder = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft Visual Studio/Installer/vswhere.exe'
    vc = subprocess.check_output([str(finder), '-latest', '-products', '*', '-requires',
                                  'Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
                                  '-find', f'VC/Auxiliary/Build/vcvars{bits}.bat'], text=True).strip()
    check(Path(vc).is_file(), 'No se encontro MSVC')
    flags = '/O1 /Z7 /fsanitize=address' if asan else '/O2'
    batch = tmp / 'compile.cmd'
    batch.write_text('@echo off\ncall "' + vc + '" >NUL\nif errorlevel 1 exit /b 1\n'
                     'set CL=\nset _CL_=\n'
                     'cl /nologo /std:c11 /utf-8 /W3 /WX /fp:strict '
                     f'{flags} /DHOST_BITS={bits} /DOBSERVE=1 test.c /Fe:test.exe\n'
                     'if errorlevel 1 exit /b 1\n.\\test.exe >output.bin\n'
                     'if errorlevel 1 exit /b 1\n'
                     'cl /nologo /std:c++20 /permissive- /EHsc /utf-8 /W3 /WX /fp:strict '
                     f'{flags} grid.cpp /Fe:grid.exe\n'
                     'if errorlevel 1 exit /b 1\n.\\grid.exe\nexit /b %errorlevel%\n',
                     encoding='ascii')
    subprocess.run([str(batch)], cwd=tmp, check=True)
    return (tmp / 'output.bin').read_bytes()


def expected(i, inv, case):
    """Construir las dos filas y los recortes de calibracion sin el empaquetador C."""
    grant = case != EMPTY and (case == ERRORS or i % 11 > 1)
    if i < 8:
        return (257 + 33 * i if grant else 0)
    plan = (0, 1, 1, 0)[((i - 8) // 2) % 4] ^ inv
    if not grant:
        return bytes([plan]) + bytes(27)
    flags = (7 if plan else 2) + (16 if i % 3 else 0) + (480 if i % 2 else 0)
    return struct.pack('<7Hh3f', flags, 10, 11+i, 12, 7+i, 4, 5100+i, i-5100, i/4, i/2,
                       i/8 if i % 3 else 0)


def interop(mode, inv, case, packets, status, y1):
    """Cruzar los emisores C con los lectores despues de la comprobacion independiente."""
    import gain_wire
    import span_wire

    sweep = span_wire.Sweep(104)
    row = dict(mode=mode, inv=inv, gain=dict(count=None, err=None, packets=[]),
               transport=sweep.transport)
    for line in packets:
        gain_wire.consume(row, line)
    gain_wire.consume(row, status)
    for line in y1:
        sweep.add(line[3:])
    row.update(sweep.finish(104, 0))
    gap = Counter()
    row['gap'] = gap
    for i in range(104):
        if case == EMPTY or i % 11 <= 1:
            continue
        good = (i + mode) % 4 != 0
        which = 'a' if good else 'x'
        weighted = i >= 8 and ((i-8)//2 % 4 in (1, 2)) != bool(inv)
        gap[which+'e'] += 1632
        gap[which+'p'] += 1632
        gap[which+'z'] += 12 if weighted else 10
        gap[which+'c'] += (257 + 33*i) if i < 8 else (7 if weighted else 11) + i
        gap['cb' if good else 'cx'] += 1
        gap['ub'] += good
    if case in (ERRORS, SHORT_PRINT):
        try:
            gain_wire.admitted(row)
        except ValueError:
            return
        raise ValueError('Lector admitio un cierre vetado')
    readings = gain_wire.admitted(row)
    check(len(readings) == 96, 'Longitud de observaciones')
    for i, value in enumerate(readings, 8):
        absent = case == EMPTY or i % 11 <= 1
        check((value is None) == absent, 'Presencia reconstruida')
        if not absent:
            check(value.r == (i/8 if i % 3 else None), 'R reconstruida')


def verify(output):
    """Cruzar cierres, copias y enlaces de seis o cuatro cuerpos Y1 sin lector G1."""
    lines = iter(output.splitlines())
    check(next(lines) == b'PASS C11 288 24', 'Aritmetica C11 incompleta')
    n_y = n_g = errors = 0
    for mode in (2, 3):
        for inv in (0, 1):
            for case in range(7):
                check(next(lines) == f'RUN {mode} {inv} {case}'.encode(), 'Orden de ensayos')
                blocked = case in (OVER_CAL, OVER_OBS, PARTIAL)
                count = 0 if blocked else 48
                packets = [next(lines) for _ in range(2*count)]
                values = [packet(line, b'G1 ', 69) for line in packets]
                n_g += len(values)
                err = 19 if case == ERRORS else int(blocked or case == SHORT_PRINT)
                errors += err
                status = next(lines)
                check(status == f'G1END count={count} err={err}'.encode(),
                      f'Cierre G1 distinto {mode} {inv} {case} {status!r}')
                size = 103 if case == PARTIAL else 104
                missing = {OVER_CAL: 4, OVER_OBS: 21}.get(case)
                bodies = {}
                y1 = []
                for turn, version in enumerate((3, 131)):
                    for i in range(size):
                        if i == missing:
                            continue
                        y1.append(next(lines))
                        y = packet(y1[-1], b'Y1 ', 105)
                        check(struct.unpack_from('<BH', y) == (version, i), 'Orden Y1')
                        if turn:
                            check(y[1:-4] == bodies[0, i][1:], 'Copia Y1')
                        bodies[turn, i] = y[:-4]
                        n_y += 1
                check(next(lines) == f'Y1END count={size} err={2 if missing else 0}'.encode(),
                      'Cierre Y1')
                for index, raw in enumerate(values):
                    turn, j = divmod(index, 48)
                    version, pair, actual, inverse, link = struct.unpack_from('<BBBBI', raw)
                    check((version, pair, actual, inverse) == ((1, 129)[turn], j, mode, inv),
                          'Orden, modo o inversion de G1')
                    if turn:
                        check(values[j][1:-4] == raw[1:-4], 'Copias distintas G1')
                    i = 8 + 2*j
                    chain = b''.join(bodies[r, k] for r in range(2) for k in (i, i+1))
                    clip = 0
                    if j < 16:
                        chain += bodies[0, j//2] + bodies[1, j//2]
                        clip = expected(j//2, inv, case)
                        if case == ERRORS and j//2 == 6:
                            clip = 1632
                    check(raw[64] == clip.to_bytes(2, 'little')[j % 2], 'Byte de calibracion')
                    check(zlib.crc32(chain) == link, 'Enlace G1 incorrecto')
                    for k in range(2):
                        row = raw[8+28*k:36+28*k]
                        if case == ERRORS and i+k < 26:
                            check(row[0] & 8, 'Veto ausente')
                        else:
                            check(row == expected(i+k, inv, case), 'Fila distinta')
                if not blocked:
                    interop(mode, inv, case, packets, status, y1)
    check(next(lines, None) is None, 'Lineas adicionales')
    print(f'PASS C11 288 cuantizaciones, 24 momentos, 28 barridos, {n_y} Y1, {n_g} G1, '
          f'{errors} errores G1 esperados, lector 8 admitidos y 8 vetados', flush=True)


def main(root, asan):
    """Usar exclusivamente un temporal nuevo y las referencias de entrada de solo lectura."""
    with tempfile.TemporaryDirectory(prefix='gain-host-') as d:
        tmp = Path(d)
        app, dl, old = generate(root, tmp)
        native(tmp, app, dl)
        grid_program(tmp, old, dl)
        digests = []
        for bits in (64, 32):
            print('MSVC', bits, 'ASan', asan, flush=True)
            result = compile_run(tmp, bits, asan)
            verify(result)
            digests.append(sha256(result).hexdigest())
        check(len(set(digests)) == 1, 'Transporte depende del ancho de puntero')
        print('PASS salida C11 reproducible', digests[0], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Directorio de DUAL y ANGLE')
    parser.add_argument('--asan', action='store_true', help='Comprobar memoria con MSVC ASan')
    args = parser.parse_args()
    main(args.root.resolve(), args.asan)
