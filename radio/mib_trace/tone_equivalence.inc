// SPDX-License-Identifier: AGPL-3.0-or-later
// Banco local de TONE. No abre dispositivos ni lee datos de radio.
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <memory>
#include <random>
#include <vector>

#pragma fp_contract(off)
using cplxf = std::complex<float>;
using wide = std::complex<double>;
using Taps = std::array<cplxf, 4>;
static_assert(sizeof(float) == 4 && std::numeric_limits<float>::is_iec559);
static_assert(sizeof(cplxf) == 2 * sizeof(float));
static constexpr int NSYM = 14, NCRS = 100, NFFT = 1024, NUSED = 600, MAXPRB = 110;
static constexpr bool FOUR_PORTS = true;
static int PCI;
static cplxf g_h2[NCRS], g_h3[NCRS];
#define CMPLXF cplxf
#define crealf std::real
#define cimagf std::imag
#define conjf std::conj
#ifndef M_SQRT1_2
#define M_SQRT1_2 0.7071067811865475244
#endif

// Las secuencias sinteticas tienen ambos signos y se reinician por prueba.
// La referencia conserva la ubicacion real de los pilotos con datos artificiales.
using srsran_sequence_state_t = std::minstd_rand;
static void srsran_sequence_state_init(srsran_sequence_state_t* s, uint32_t seed)
{
    s->seed(seed);
}
static void srsran_sequence_state_gen_f(srsran_sequence_state_t* s, float a, float* v, int n)
{
    for (int j = 0; j < n; ++j) v[j] = ((*s)() & 1) ? -a : a;
}

enum gap_index { GAP_E, GAP_PROCESSED, GAP_TRUNCATED, GAP_PARTIAL, GAP_ZERO,
                 GAP_CLIPPED, GAP_NONFINITE, GAP_SHORT_BLOCK, GAP_PARTIAL_BLOCK, GAP_COUNT };
struct gap_block { unsigned count[GAP_COUNT]; };
struct dl_control_crs { cplxf h0[NCRS], h1[NCRS]; };
struct Input {
    int rb, count, parity, cfi;
    uint32_t seed;
    dl_control_crs control;
    cplxf grid[NSYM][NFFT];
};
struct Sample {
    int symbol, left, right;
    float gain[3], bits[2][4], llr[4];
    int16_t quantized[4];
    Taps taps;
};
struct Trace {
    std::vector<Sample> pairs;
    std::array<int, 3> d[2], n;
    std::array<int, 17> reference;
    std::array<float, 2> sum[2][3];
};

namespace boundary {
#include "boundary.inc"
}
namespace tone {
#include "tone.inc"
}

// Dejar contexto reproducible si algun control falla.
static int scenario = 0;
static size_t current = 0;
static void require(bool ok, const char* name)
{
    if (!ok) {
        std::fprintf(stderr, "FAIL %s escenario=%d par=%zu\n", name, scenario, current);
        std::exit(EXIT_FAILURE);
    }
}

static bool exact(float a, float b)
{
    return std::bit_cast<uint32_t>(a) == std::bit_cast<uint32_t>(b);
}

// Oraculo independiente en doble precision. Se proyecta el vector observado
// sobre cada columna del canal 2 por 2. La segunda coordenada esta conjugada.
// La cota escala con la suma de contribuciones antes de cancelar terminos.
static bool oracle(const Taps& h, cplxf r0, cplxf r1, const float* gains, const float* bits)
{
    const wide columns[2][2] = {{h[0], std::conj(h[3])}, {-h[2], std::conj(h[1])}};
    const wide received[2] = {r0, std::conj(r1)};
    constexpr double eps = 16 * std::numeric_limits<float>::epsilon();
    for (int i = 0; i < 2; ++i) {
        double power = 0, size = 0;
        wide dot = 0;
        for (int j = 0; j < 2; ++j) {
            wide product = std::conj(columns[i][j]) * received[j];
            power += std::norm(columns[i][j]);
            size += std::abs(product);
            dot += product;
        }
        double inverse = 4 * power > double(1e-9f) ? 1 / power : 0;
        double gain = inverse * 0.5;
        if (!(std::abs(gains[i] - gain) <= eps * gain)) return false;
        wide z = (i ? std::conj(dot) : dot) * inverse;
        for (int k = 0; k < 2; ++k) {
            double want = k ? z.imag() : z.real(), got = bits[2 * i + k];
            if (!(std::abs(got - want) <= eps * inverse * size)) return false;
            if (want != 0 && (got == 0 || std::signbit(got) != std::signbit(want))) return false;
        }
    }
    return true;
}

// Verificar la entrada ya interpolada con el mismo calculo de ganancia de TONE.
static Sample single(const Taps& h, cplxf r0, cplxf r1)
{
    tone::smooth_dual pair{};
    auto& t = *std::construct_at(&pair.tone);
    t.xa = h[0];
    t.xb = h[1];
    t.ya = h[2];
    t.yb = h[3];
    require(tone::tone_gains(&t), "potencia finita");
    Sample r{};
    r.gain[0] = t.gain;
    r.gain[1] = t.gain0;
    r.gain[2] = t.gain1;
    tone::tone_soft(&pair, r0, r1, r.bits[0], r.bits[1], true);
    require(oracle(h, r0, r1, r.gain + 1, r.bits[1]), "oraculo directo");
    return r;
}

// Los dieciseis patrones combinan ambas polaridades en las cuatro componentes.
static void vectors()
{
    const cplxf x(1, -0.5f), y(0.25f, 0.5f);
    const Taps flat = {x, x, y, y};
    const Taps turn = {x, -x, y, -y};
    const Taps adverse = {1.5f, 0.5f, 1.5f, 0.5f};
    for (int i = 0; i < 16; ++i) {
        current = i;
        const cplxf s0(i & 1 ? -1.0f : 1.0f, i & 2 ? -1.0f : 1.0f);
        const cplxf s1(i & 4 ? -1.0f : 1.0f, i & 8 ? -1.0f : 1.0f);
        for (const auto& h : {flat, turn, adverse}) {
            const cplxf r0 = h[0] * s0 - h[2] * std::conj(s1);
            const cplxf r1 = h[1] * s1 + h[3] * std::conj(s0);
            const auto p = single(h, r0, r1);
            if (h == flat) {
                require(exact(p.gain[0], p.gain[1]) && exact(p.gain[0], p.gain[2]), "plano ganancias");
                for (int k = 0; k < 4; ++k)
                    require(exact(p.bits[0][k], p.bits[1][k]), "plano componentes");
            }
            if (h == turn) require(p.gain[0] == 0, "giro de fase");
            // El canal adverso deja un termino cruzado de menos 0.8.
            const float leak = h == adverse ? 0.8f : 0.0f;
            const cplxf a(p.bits[1][0], p.bits[1][1]), b(p.bits[1][2], p.bits[1][3]);
            require(std::abs(a - (s0 - leak * std::conj(s1))) < 1e-6f &&
                    std::abs(b - (s1 - leak * std::conj(s0))) < 1e-6f, "mezcla residual");
        }
    }
    // Probar ambos lados del umbral y construir potencia exactamente igual en float.
    const float limit = 1e-9f;
    float hi = std::sqrt(limit);
    if (hi * hi <= limit) hi = std::nextafter(hi, 1.0f);
    const float lo = std::nextafter(hi, 0.0f);
    const float trim = std::sqrt(limit - lo * lo);
    float g = -1;
    require(lo * lo < limit && hi * hi > limit && lo * lo + trim * trim == limit,
            "vecinos de potencia");
    require(tone::tone_gain({lo, trim}, 0, &g) && g == 0, "umbral estricto");
    const cplxf r0(0.5f, -1), r1(0.75f, 2);
    single({0, 0, 0, 0}, r0, r1);
    single({lo / 2, hi / 2, 0, 0}, r0, r1);
    single({0, 0, lo / 2, hi / 2}, r0, r1);
    require(!tone::tone_gain(std::numeric_limits<float>::infinity(), 0, &g) &&
            !tone::tone_gain(0, std::numeric_limits<float>::quiet_NaN(), &g) &&
            !tone::tone_gain(std::numeric_limits<float>::max(), 0, &g), "no finitos");
    // La misma comprobacion que admite la salida valida debe rechazar dos mutaciones.
    const Taps asym = {x, {0.5f, 1.0f}, y, {1.0f, 1.0f}};
    auto p = single(asym, r0, r1);
    p.bits[1][0] *= -1;
    require(!oracle(asym, r0, r1, p.gain + 1, p.bits[1]), "signo invertido no detectado");
    p.bits[1][0] *= -1;
    std::swap(p.gain[1], p.gain[2]);
    require(!oracle(asym, r0, r1, p.gain + 1, p.bits[1]), "ganancias cruzadas no detectadas");
    std::puts("Vectores 16 planos, 16 giros, 16 adversos, 3 de corte y 1 asimetrico. "
              "Umbral exacto, no finitos y 2 mutaciones detectadas.");
}

// Construir rejillas reproducibles. Solo se rellenan tonos activos, sin DC.
// La geometria independiente se enumera por PRB, omitiendo pilotos y el centro.
struct Coverage {
    size_t grants = 0, pairs = 0, ordinary = 0, crs = 0, skipped = 0;
    size_t state[3]{}, clipped = 0, zero = 0;
};

static int bin(int tone)
{
    return tone < NUSED / 2 ? NFFT - NUSED / 2 + tone : tone - NUSED / 2 + 1;
}

static void fill(Input& input)
{
    std::minstd_rand generator(input.seed);
    auto next = [&]() {
        return (int(generator() % 4097) - 2048) * (1.0f / 1024);
    };
    for (auto *h : {input.control.h0, input.control.h1, g_h2, g_h3})
        for (int i = 0; i < NCRS; ++i) h[i] = {next(), next()};
    for (auto& grid : input.grid) {
        grid[0] = {std::numeric_limits<float>::quiet_NaN(), 0};
        for (int i = 0; i < NUSED; ++i) grid[bin(i)] = {next(), next()};
    }
}

// Comparar acumuladores antes y despues de reducir D a enteros.
static void dispersion(const Trace& left, int a, const Trace& right, int b)
{
    require(left.d[a] == right.d[b] && left.n == right.n, "D o cuentas");
    for (int s = 0; s < 3; ++s)
        for (int k = 0; k < 2; ++k)
            require(exact(left.sum[a][s][k], right.sum[b][s][k]), "momentos de D");
}

// Contrastar la seleccion activa y la cuantizacion con la secuencia sintetica.
static void active(const Sample& sample, int arm, int bit, float sign)
{
    float value = -sample.bits[arm][bit] * sign * 20.0f;
    require(std::isfinite(value) && exact(value, sample.llr[bit]), "LLR flotante");
    require(static_cast<int16_t>(std::clamp(value, -127.0f, 127.0f)) == sample.quantized[bit],
            "LLR cuantizado");
}

static void compare(const Input& input, bool measured, Coverage& count)
{
    current = 0;
    Trace before, after, alternate;
    require(!boundary::evaluate(input, measured, measured, before), "BOUNDARY");
    require(!tone::evaluate(input, measured, false, after), "TONE A");
    require(before.reference == after.reference, "pilotos y renovaciones");
    dispersion(before, measured, after, 0);
    if (measured) {
        require(!tone::evaluate(input, true, true, alternate), "TONE B");
        require(alternate.reference == after.reference, "pilotos dependen de seleccion");
        for (int arm = 0; arm < 2; ++arm) dispersion(after, arm, alternate, arm);
    } else dispersion(before, 1, after, 1);
    require(before.pairs.size() == after.pairs.size() &&
            (!measured || alternate.pairs.size() == after.pairs.size()), "numero de pares");

    std::minstd_rand signs(input.seed);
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
                require(current < before.pairs.size(), "falta par");
                const auto& prev = before.pairs[current];
                const auto& a = after.pairs[current];
                const auto& b = measured ? alternate.pairs[current] : a;
                for (auto* p : {&prev, &a, &b})
                    require(p->symbol == l && p->left == left && p->right == right,
                            "orden de tonos y huecos");
                require(exact(prev.gain[measured], a.gain[0]), "ganancia control");
                if (measured) {
                    for (int j = 0; j < 4; ++j)
                        require(exact(prev.taps[j].real(), a.taps[j].real()) &&
                                exact(prev.taps[j].imag(), a.taps[j].imag()), "puerto o interpolacion");
                    require(oracle(prev.taps, input.grid[l][bin(left)], input.grid[l][bin(right)],
                                   a.gain + 1, a.bits[1]), "oraculo en rejilla");
                    for (int j = 0; j < 3; ++j)
                        require(exact(a.gain[j], b.gain[j]), "ganancia segun seleccion");
                } else require(exact(prev.gain[1], a.gain[1]), "ganancia de calibracion");
                for (int j = 0; j < 4; ++j) {
                    require(exact(prev.bits[measured][j], a.bits[0][j]), "control componente");
                    require(exact(prev.llr[j], a.llr[j]) && prev.quantized[j] == a.quantized[j],
                            "LLR frente a BOUNDARY");
                    if (!measured)
                        require(exact(prev.bits[1][j], a.bits[1][j]), "calibracion suavizada");
                    else
                        require(exact(a.bits[0][j], b.bits[0][j]) && exact(a.bits[1][j], b.bits[1][j]),
                                "componente segun seleccion");
                    float sign = (signs() & 1) ? -1.0f : 1.0f;
                    active(a, 0, j, sign);
                    if (measured) active(b, 1, j, sign);
                    count.zero += a.quantized[j] == 0;
                    count.clipped += std::abs(a.llr[j]) > 127.0f;
                }
                ++count.state[measured ? (l >= 4) + (l >= 8) : 0];
                ++(pilot ? count.crs : count.ordinary);
                ++current;
                left = -1;
            }
            require(left == -1, "tono suelto");
        }
    }
    require(current == before.pairs.size(), "sobran pares");
    count.pairs += current;
    ++count.grants;
}

static void report(const char* label, const Coverage& c)
{
    require(c.zero && c.clipped && c.ordinary && c.crs && c.skipped, "cobertura");
    std::printf("%s asignaciones=%zu pares=%zu componentes_por_ruta=%zu datos=%zu CRS=%zu "
                "huecos_PRB_simbolo=%zu inicial=%zu s4=%zu s8=%zu LLR_cero=%zu LLR_recorte=%zu\n",
                label, c.grants, c.pairs, 4 * c.pairs, c.ordinary, c.crs, c.skipped,
                c.state[0], c.state[1], c.state[2], c.zero, c.clipped);
}

int main()
{
    vectors();
    Coverage calibration, measurement;
    // Incluir extremos de banda, ambos limites de DC y asignaciones que lo cruzan.
    const int grants[][2] = {{0, 2}, {48, 2}, {23, 2}, {25, 2}, {24, 3}, {21, 8}, {0, 50}};
    for (int pci = 0; pci < 6; ++pci)
        for (int parity = 0; parity < 2; ++parity)
            for (int cfi = 1; cfi <= 3; ++cfi)
                for (auto& grant : grants) {
                    PCI = pci;
                    Input input{};
                    input.rb = grant[0];
                    input.count = grant[1];
                    input.cfi = cfi;
                    input.parity = parity;
                    input.seed = static_cast<uint32_t>(++scenario);
                    fill(input);
                    compare(input, false, calibration);
                    compare(input, true, measurement);
                }
    require(measurement.state[0] && measurement.state[1] && measurement.state[2], "etapas");
    report("Calibracion", calibration);
    report("Medida", measurement);
    std::puts("PASS sintetico en MSVC. Sin radio, FFT, secuencias LTE, turbo, CRC ni Xtensa.");
    return 0;
}
