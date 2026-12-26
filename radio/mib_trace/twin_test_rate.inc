/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Oraculo de PC. Los valores sinteticos no se escriben fuera de este proceso. */
#ifdef NDEBUG
#error Se requieren todas las comprobaciones
#endif
#include <assert.h>
#include <float.h>
#include <limits.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
_Static_assert(sizeof(void *) * CHAR_BIT == HOST_BITS, "ABI inesperada");
/* MSVC avisa al combinar las dos enumeraciones de banderas del firmware. */
#pragma warning(push)
#pragma warning(disable : 5287)
#include "rate.inc"
#pragma warning(pop)

enum { PROTECT = 16, MAX_N = 3 * (1024 + 4), MAX_ROOM = 3168, FILL = 0x5a5a };
enum route { CAL, UW, WU, UU, WW, FLAT };
static int k, rv, e, route, index_now;
static unsigned cases, components, identical, different, unused, rejection;
#define REQUIRE(test) do { if (!(test)) { \
    fprintf(stderr,"Fallo en linea %d K=%d RV=%d E=%d via=%d indice=%d %s\n", \
            __LINE__, k, rv, e, route, index_now, #test); exit(1); } } while (0)

/* Tres regiones disjuntas con guardas antes y despues de su capacidad local. */
struct region {
    int16_t words[PROTECT + MAX_ROOM + 32 + PROTECT];
};
__declspec(align(16)) static struct region primary, secondary, scratch;
static int16_t *start(struct region *region) { return region->words + PROTECT; }

static void guard(struct region *region, int room)
{
    for (int i = 0; i < PROTECT; ++i) REQUIRE(region->words[i] == FILL);
    for (size_t i = PROTECT + room; i < sizeof region->words / sizeof *region->words; ++i)
        REQUIRE(region->words[i] == FILL);
}

/* Construir en sentido directo las tres matrices con sus posiciones vacias.
 * Rotar la tercera antes de leer por columnas. No se usan RMPERM ni rm_isdummy.
 * order contiene una vuelta completa desde el comienzo de la version elegida. */
static int labels[MAX_ROOM], order[MAX_N];
static int layout(int length, int version)
{
    int rows = (length + 31) / 32;
    int plane = rows * 32, cells = 3 * plane;
    int matrix[3][MAX_ROOM / 3];
    for (int stream = 0; stream < 3; ++stream)
        for (int p = 0; p < plane; ++p) {
            int bit = p - (plane - length);
            matrix[stream][p] = bit < 0 ? -1 : bit * 3 + stream;
        }
    int head = matrix[2][0];
    memmove(matrix[2], matrix[2] + 1, (plane - 1) * sizeof head);
    matrix[2][plane - 1] = head;
    int next = 0;
    for (unsigned col = 0; col < 32; ++col) {
        int reversed = 0;
        for (int b = 0; b < 5; ++b) reversed = reversed * 2 + ((col >> b) & 1);
        for (int r = 0; r < rows; ++r, ++next) {
            int offset = 32 * r + reversed;
            labels[next] = matrix[0][offset];
            labels[plane + next * 2] = matrix[1][offset];
            labels[plane + next * 2 + 1] = matrix[2][offset];
        }
    }
    bool seen[MAX_N] = {false};
    int count = 0, first = cells * version / 4 + 2 * rows;
    for (int j = 0; j < cells; ++j) {
        int slot = (first + j) % cells, target = labels[slot];
        if (target < 0) continue;
        REQUIRE(target < 3 * length && !seen[target]);
        seen[target] = true;
        order[count++] = slot;
    }
    REQUIRE(count == 3 * length);
    return cells;
}

/* Truncar en doble tras redondear una vez el producto a binary32. */
static int quant(double value)
{
    return (int)trunc(fmin(127.0, fmax(-127.0, value)));
}

/* El primer caso de cada longitud mide las dos fronteras por signo y peso.
 * El ultimo fuerza la mayor acumulacion legal con ambos signos y con ceros. */
static void run_case(int size, int version, int length, int selection, bool extreme)
{
    k = size;
    rv = version;
    e = length;
    route = selection;
    index_now = -1;
    const int n = 3 * (k + 4), cap = layout(k + 4, rv);
    bool pair = selection != CAL, weighted = selection == WU || selection == WW;
    bool identity = selection == UU || selection == WW;
    int16_t *a = start(&primary), *b = start(&secondary), *tmp = start(&scratch);
    memset(&primary, 0x5a, sizeof primary);
    memset(&secondary, 0x5a, sizeof secondary);
    memset(&scratch, 0x5a, sizeof scratch);
    struct twin_rate rate = {0};
    struct gap_block gap = {0};
    struct gain_row row = {0};
    row.flags = weighted ? GAIN_PLAN | GAIN_APPLIED : 0;
    REQUIRE(twin_prepare(&rate, k, e, rv, a, cap + 32, pair ? b : NULL, pair ? cap : 0, identity));
    for (int j = 0; j < cap; ++j)
        REQUIRE(a[j] == 10000 && b[j] == (pair ? 10000 : FILL));
    int sum[2][MAX_N] = {{0}}, visits[MAX_ROOM] = {0};
    unsigned zu = 0, zw = 0, cu = 0, cw = 0, added = 0, tail_flags = 0;
    const float levels[] = {0, nextafterf(0, 1), nextafterf(1, 0), 1, nextafterf(1, 2),
                            nextafterf(127, 0), 127, nextafterf(127, 128), 128, 80, 2, 0.5f};
    const float weights[] = {0, 0.5f, 1, 2, 0.33333334f, 7, 0.0625f};
    uint32_t random = 0x7b003aU + size + version * 1009;
    for (int j = 0; j < e; ++j) {
        index_now = j;
        int slot = order[j % n], target = labels[slot];
        random = 1664525U * random + 1013904223U;
        float u = j < 24 ? (j & 1 ? -1 : 1) * levels[j / 2] :
                          ((int)(random >> 16) - 32768) / 193.0f;
        float weight = weights[(random >> 8) % 7];
        if (extreme) {
            u = target % 2 ? -127.0f : 127.0f;
            weight = target % 3 == 0 ? 0.0f : 2.0f;
        }
        if (selection == FLAT) weight = 1;
        if (!pair) weight = 0;
        const bool tail = j >= 3 * e / 4;
        volatile float w = (float)((double)u * (double)weight);
        const bool z0 = fabs((double)u) < 1, z1 = fabs((double)w) < 1;
        const bool c0 = fabs((double)u) > 127, c1 = fabs((double)w) > 127;
        zu += z0; zw += z1; cu += c0; cw += c1; added += !z0 && z1;
        if (tail) tail_flags |= 32 * c0 + 64 * c1 + 128 * (!z0 && z1);
        int x = quant(u), y = quant(w);
        sum[0][target] += weighted ? y : x;
        sum[1][target] += weighted != identity ? x : y;
        ++visits[slot];
        REQUIRE(twin_push(&rate, pair ? &row : NULL, &gap, u, weight, tail));
        REQUIRE(a[slot] == sum[0][target]);
        REQUIRE(!pair || b[slot] == sum[1][target]);
    }
    REQUIRE(!gap.count[GAP_NONFINITE] && gap.count[GAP_ZERO] == (weighted ? zw : zu));
    REQUIRE(gap.count[GAP_CLIPPED] == (weighted ? cw : cu));
    if (pair) {
        REQUIRE(row.zero_u == zu && row.clip_u == cu && row.zero_w == zw && row.clip_w == cw);
        REQUIRE(row.added == added && row.flags == (tail_flags | (weighted ? 5U : 0U)));
    }
    for (int j = 0; j < cap; ++j) {
        index_now = j;
        int target = labels[j];
        REQUIRE(target >= 0 || !visits[j]);
        REQUIRE(visits[j] <= (length + n - 1) / n);
        if (!visits[j]) ++unused;
        REQUIRE(a[j] == (visits[j] ? sum[0][target] : 10000));
        REQUIRE(!pair || b[j] == (visits[j] ? sum[1][target] : 10000));
    }
    bool equal = false;
    REQUIRE(twin_unpack(&rate, tmp, n + 16, &equal));
    bool same = !memcmp(sum[0], sum[1], n * sizeof(int));
    REQUIRE(!pair || equal == same);
    if (pair) {
        identical += same;
        different += !same;
        if (identity || selection == FLAT) REQUIRE(same);
    }
    for (int j = 0; j < n; ++j) {
        index_now = j;
        REQUIRE(a[j] == sum[0][j] && (!pair || b[j] == sum[1][j]));
        REQUIRE(abs(a[j]) <= 78 * 127 && (!pair || abs(b[j]) <= 78 * 127));
    }
    for (int j = 0; j < 16; ++j) REQUIRE(!a[n + j]);
    guard(&primary, cap + 32);
    guard(&secondary, pair ? cap : 0);
    guard(&scratch, n + 16);
    components += e;
    ++cases;
}

/* Probar todas las dimensiones enteras y las fronteras adyacentes a las
 * reservas. El limite de 78 vueltas vale tambien para la calibracion. */
#define REJECT(expr) do { REQUIRE(!(expr)); ++rejection; } while (0)
static void bounds(void)
{
    int16_t *a = start(&primary), *b = start(&secondary), *tmp = start(&scratch);
    struct twin_rate r = {0};
    struct gap_block gap = {0};
    struct gain_row row = {0};
    bool equal = false;
    for (k = -1; k <= 1056; ++k) {
        bool legal = k >= 40 && k <= 1024 && !(k % (k <= 512 ? 8 : 16));
        if (!legal) {
            REJECT(twin_prepare(&r, k, 4, 0, a, MAX_ROOM + 32, b, MAX_ROOM, false));
            REJECT(twin_prepare(&r, k, 4, 0, a, MAX_ROOM + 32, NULL, 0, false));
            continue;
        }
        int n = 3 * (k + 4), cap = layout(k + 4, 0);
        int need = n + 16 > cap ? n + 16 : cap;
        REQUIRE(twin_prepare(&r, k, 4, 0, a, need, b, cap, false));
        REJECT(twin_prepare(&r, k, 4, 0, a, need - 1, b, cap, false));
        REJECT(twin_prepare(&r, k, 4, 0, a, need, b, cap - 1, false));
        REJECT(twin_prepare(&r, k, 4, 0, a, need, a + need - 1, cap, false));
        REJECT(twin_prepare(&r, k, 4, 0, a + cap - 1, need, a, cap, false));
        int ceiling = 78 * n < 65532 ? 78 * n : 65532;
        for (int pair = 0; pair <= 1; ++pair) {
            REQUIRE(twin_prepare(&r, k, ceiling, 3, a, need, pair ? b : NULL, pair ? cap : 0, false));
            REJECT(twin_prepare(&r, k, ceiling + 4, 3, a, need, pair ? b : NULL, pair ? cap : 0, false));
        }
        REQUIRE(twin_prepare(&r, k, 4, 2, a, need, b, cap, false));
        for (int j = 0; j < 3; ++j) REQUIRE(twin_push(&r, &row, &gap, 1, 1, false));
        REJECT(twin_unpack(&r, tmp, n + 16, &equal));
        REQUIRE(twin_push(&r, &row, &gap, 1, 1, false));
        REJECT(twin_push(&r, &row, &gap, 1, 1, false));
        REJECT(twin_unpack(&r, tmp, n + 15, &equal));
        REJECT(twin_unpack(&r, a + need - 1, n + 16, &equal));
        REJECT(twin_unpack(&r, b + cap - 1, n + 16, &equal));
        REQUIRE(twin_unpack(&r, tmp, n + 16, &equal) && equal);
    }
    k = 40;
    e = 4;
    rv = 0;
    memset(&primary, 0x5a, sizeof primary);
    memset(&secondary, 0x5a, sizeof secondary);
    const int bad[] = {INT_MIN, -4, 0, 1, 2, 3, 6, 78 * 132 + 4, 65535, 65536, INT_MAX};
    for (size_t j = 0; j < sizeof bad / sizeof *bad; ++j)
        REJECT(twin_prepare(&r, k, bad[j], 3, a, 224, b, 192, false));
    REJECT(twin_prepare(&r, k, e, -1, a, 224, b, 192, false));
    REJECT(twin_prepare(&r, k, e, 4, a, 224, b, 192, false));
    REJECT(twin_prepare(NULL, k, e, rv, a, 224, b, 192, false));
    REJECT(twin_prepare(&r, k, e, rv, NULL, 224, b, 192, false));
    REJECT(twin_prepare(&r, k, e, rv, a, 224, NULL, 192, false));
    REJECT(twin_prepare(&r, k, e, rv, a, 224, NULL, 0, true));
    REJECT(twin_prepare(&r, k, e, rv, a, 224, a, 192, true));
    REJECT(twin_prepare(&r, k, e, rv, (void *)((char *)a + 1), 224, b, 192, false));
    REJECT(twin_prepare(&r, k, e, rv, a, 224, (void *)((char *)b + 1), 192, false));
    guard(&primary, 0);
    guard(&secondary, 0);
    REQUIRE(twin_prepare(&r, k, e, rv, a, 224, b, 192, true));
    REJECT(twin_push(NULL, &row, &gap, 1, 1, true));
    REJECT(twin_push(&r, NULL, &gap, 1, 1, true));
    REJECT(twin_push(&r, &row, NULL, 1, 1, true));
    for (int j = 0; j < e; ++j) REQUIRE(twin_push(&r, &row, &gap, 1, 1, true));
    REJECT(twin_unpack(&r, NULL, 148, &equal));
    REJECT(twin_unpack(&r, tmp, 148, NULL));
    REJECT(twin_unpack(&r, (void *)((char *)tmp + 1), 148, &equal));
    REJECT(twin_unpack(NULL, tmp, 148, &equal));
    REQUIRE(twin_unpack(&r, tmp, 148, &equal) && equal);
}

/* Una perturbacion entre las dos sumas debe sobrevivir a la siguiente vuelta.
 * Esto detecta tambien una copia de la primaria en lugar del segundo recorrido. */
static void negatives(void)
{
    int16_t *a = start(&primary), *b = start(&secondary), *tmp = start(&scratch);
    k = 40;
    e = 264;
    for (rv = 0; rv < 4; ++rv) {
        int cap = layout(k + 4, rv);
        for (int injected = 0; injected < 3; ++injected) {
            struct twin_rate r = {0};
            struct gap_block gap = {0};
            struct gain_row row = {0};
            bool equal = true;
            REQUIRE(twin_prepare(&r, k, e, rv, a, cap + 32, b, cap, true));
            for (int j = 0; j < e; ++j) {
                REQUIRE(twin_push(&r, &row, &gap, 3.75f, 0.25f, false));
                if (j == 131 && !injected) ++b[order[131]];
            }
            if (injected == 1) a[order[0]] = -10000;
            if (injected == 2) b[order[0]] = 10001;
            REJECT(twin_unpack(&r, tmp, 148, &equal));
            REQUIRE(!equal);
        }
    }
    rv = 2;
    const float bad[][2] = {{NAN, 1}, {INFINITY, 1}, {-INFINITY, 0},
                            {1, NAN}, {1, INFINITY}, {1, -INFINITY}, {2, -1},
                            {FLT_MAX, 2}, {-FLT_MAX, 2}, {2, FLT_MAX}};
    for (route = CAL; route <= WW; ++route) {
        bool first_w = route == WU || route == WW;
        for (size_t j = 0; j < sizeof bad / sizeof *bad; ++j) {
            if (!route && isfinite(bad[j][0])) continue;
            struct twin_rate r = {0};
            struct gap_block gap = {0};
            struct gain_row row = {0};
            row.flags = first_w ? GAIN_APPLIED | GAIN_PLAN : 0;
            REQUIRE(twin_prepare(&r, k, e, rv, a, 224, route ? b : NULL, route ? 192 : 0,
                                 route == UU || route == WW));
            REJECT(twin_push(&r, route ? &row : NULL, &gap, bad[j][0], bad[j][1], true));
            REQUIRE(!r.seen && (!route || (row.flags & GAIN_ERROR)));
            volatile float first = first_w ? bad[j][0] * bad[j][1] : bad[j][0];
            REQUIRE(gap.count[GAP_NONFINITE] == (unsigned)!isfinite(first));
            for (int p = 0; p < 192; ++p)
                REQUIRE(a[p] == 10000 && (!route || b[p] == 10000));
        }
    }
}

int main(void)
{
    unsigned lengths = 0;
    for (int size = 40; size <= 1024; size += size < 512 ? 8 : 16) {
        ++lengths;
        int n = 3 * (size + 4);
        for (int version = 0; version < 4; ++version) {
            for (int via = CAL; via <= FLAT; ++via) {
                run_case(size, version, n - 4, via, false);
                run_case(size, version, 2 * n + 4, via, false);
            }
            run_case(size, version, 4, UW, false);
            run_case(size, version, n, WU, false);
            run_case(size, version, 78 * n < 65532 ? 78 * n : 65532,
                     version & 1 ? UW : WU, true);
        }
    }
    REQUIRE(lengths == 92 && cases == 92 * 4 * 15 && identical && different && unused);
    bounds();
    negatives();
    printf("PASS dematch  K=%u RV=4 casos=%u componentes=%u iguales=%u distintos=%u "
           "huecos=%u rechazos=%u\n", lengths, cases, components, identical, different, unused, rejection);
    return 0;
}
