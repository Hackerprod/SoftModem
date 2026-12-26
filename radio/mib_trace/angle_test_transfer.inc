/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Dos compilaciones del mismo banco de PC con los fragmentos de ambas imagenes. */
#ifdef NDEBUG
#error Se requieren todas las comprobaciones
#endif
#include <assert.h>
#include <float.h>
#include <limits.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdarg.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
_Static_assert(sizeof(void *) * CHAR_BIT == HOST_BITS, "ABI inesperada");

static float scratch[4096 + 8];
static float *g_x0 = scratch, *g_x1 = scratch + 2048;
static int reporting, ticks, sent, fault;
enum { NORMAL, ERRORS, EMPTY, OVER_CAL, OVER_OBS, SHORT_PRINT, PARTIAL, RUNS };

/* Solo se admite una espera por intento de emision y fuera de la inspeccion. */
static void vTaskDelay(unsigned n)
{
    assert(reporting && n == 1);
    ticks++;
}
static int write_line(const char *format, ...)
{
    assert(reporting);
    va_list args;
    va_start(args, format);
    int n = vprintf(format, args);
    va_end(args);
    if (!strncmp(format, "AG1 ", 4) && ++sent == 5 && fault == SHORT_PRINT) return n - 1;
    return n;
}
static uint32_t esp_rom_crc32_le(uint32_t value, const uint8_t *data, size_t n)
{
    uint32_t x = ~value;
    while (n--) {
        x ^= *data++;
        for (int j = 0; j < 8; j++)
            x = (x >> 1) ^ ((x & 1) ? 0xedb88320U : 0);
    }
    return ~x;
}

/* El compilador de PC no reconoce el tipo complejo C99 en C11.
 * quality_add usa solo estos dos accesos del par complejo. */
typedef struct { float re, im; } cplxf;
#define crealf(z) ((z).re)
#define cimagf(z) ((z).im)
#pragma warning(push)
#pragma warning(disable : 5287)
#define printf write_line
#include "application.inc"
#undef printf
#include "physical.inc"
#pragma warning(pop)

struct quality_row *quality_current;
struct smooth_row *smooth_current;
struct late_row *late_current;
struct epoch_counts *epoch_current;
int si_used_rv;
static struct phase_row rows[PHASE_CAPACITY];
static int status_counts[1];
static unsigned work_cycles;
struct stats { int grants, si_crc; };
static uint32_t sdr_cycles32(void) { return 0; }
static void esp_sdr_dl_set_cfo(float x) { assert(x == 0); }

static bool same_bytes(const void *ptr, size_t n, unsigned char val)
{
    const unsigned char *p = ptr;
    while (n--) if (*p++ != val) return false;
    return true;
}
static void guards(void)
{
    assert(same_bytes(g_x0, LATE_OFFSET, 0xa1));
    assert(same_bytes((unsigned char *)g_x0 + LATE_OFFSET + LATE_BYTES,
                      2048 * sizeof *g_x0 - LATE_OFFSET - LATE_BYTES, 0xa1));
    assert(same_bytes((unsigned char *)g_x1 + QUALITY_BYTES,
                      sizeof scratch - 2048 * sizeof *g_x1 - QUALITY_BYTES, 0xa1));
}
static void setup(int mode)
{
    memset(scratch, 0xa1, sizeof scratch);
    memset(rows, 0, sizeof rows);
    memset(join_rows, 0, sizeof join_rows);
    memset(&join_state, 0, sizeof join_state);
    anchor_run = (struct anchor_sweep *)(void *)g_x1;
    discard(anchor_run, QUALITY_BYTES);
    quality_rows = anchor_run->rows;
    late_rows = (struct late_row *)(void *)((unsigned char *)g_x0 + LATE_OFFSET);
    discard(late_rows, LATE_BYTES);
    phase_mode = mode;
    phase_rows = rows;
    phase_count = 0;
    ticks = sent = reporting = 0;
    assert(!((uintptr_t)anchor_run % _Alignof(struct anchor_sweep)));
    guards();
}

/* Los dos sumandos producen un vector con signo y una energia adicional.
 * Python deriva su forma cerrada sin leer los valores de la implementacion C. */
static struct quality_pair sample(int i, int k)
{
    static const int xy[][2] = {
        {3,4}, {-3,4}, {-3,-4}, {3,-4}, {0,5}, {0,-5}, {5,0}, {-5,0},
        {8,15}, {-8,15}, {-8,-15}, {8,-15}
    };
    int index = (i + phase_mode + 3 * k) % 12;
    int x = xy[index][0], y = xy[index][1], m = k + 1;
    if (k && (i + k) % 17 == 0) x = y = 0;
    struct quality_pair p = {0};
    quality_add(&p, (cplxf){3,4}, (cplxf){(float)(3*x - 4*y), (float)(4*x + 3*y)});
    quality_add(&p, (cplxf){0,0}, (cplxf){(float)(5*m), 0});
    assert(p.re == 25 * x && p.im == 25 * y && p.left == 25 &&
           p.right == 25 * (x*x + y*y + m*m));
    return p;
}

#if OBSERVE
#include "angle_test_observer.inc"
#endif

/* Sustituir solo la entrada y los indicadores de la inspeccion de SI.
 * El fragmento de aplicacion mantiene la transferencia, el seguimiento y Y1. */
static void inspect_capture(struct stats *s, const uint32_t *words, int cp, float cfo)
{
    int i = phase_count - 1;
    assert(!words && !cp && quality_current && smooth_current && !ticks);
    assert(cfo == anchor_run->hz[i]);
    assert(same_bytes(quality_current, sizeof *quality_current, 0));
    assert((i >= ANCHOR_CAL) == !!late_current && !!late_current == !!epoch_current);
    bool grant = fault != EMPTY && (fault == ERRORS ? i != 15 : (i % 11 > 1));
    int phase = rows[i].phase;
    si_used_rv = grant ? join_rv(phase) : -1;
    join_rows[i].trust = grant && (fault != PARTIAL || i % 7 != 0);
    struct quality_pair p[6];
    int t[6];
    for (int j = 0; j < 6; j++) {
        p[j] = sample(i, j);
        assert(quality_coherence(&p[j], &t[j]));
    }
#if OBSERVE
    assert(angle_current() == (i < ANCHOR_CAL ? NULL : &anchor_run->angles[i - ANCHOR_CAL]));
    if (grant || (fault == ERRORS && i == 15)) {
        int which = fault == ERRORS ? i : -1;
        struct angle_row *row = angle_current();
        source01(p[0], p[1], which != 8);
        if (which == 9) source01(p[0], p[1], true);
        if (i >= ANCHOR_CAL) {
            if (which == 10) p[3].left = 0;
            source23(p[2], p[3]);
            if (which != 11) source11(p[4], p[5]);
            if (which == 12) row->pq[1] = -row->pq[1];
            if (which == 13) row->pq[9] = 10001;
            if (which == 14) row->pq[5] = row->pq[4] = 0;
        }
    }
#endif
    if (!grant) return;
    s->grants++;
    bool accepted = (i + phase_mode) % 4 != 0;
    s->si_crc += accepted;
    status_counts[0] += accepted && i % 6 != 0;
    *quality_current = (struct quality_row){
        7+i, 12, 3, 128+i, 201+i, 302+i, 403+i, 504+i, 605+i, 706+i, t[0],
        (int)lroundf(1000.0f * atan2f(p[0].im, p[0].re)), 0
    };
    if ((fault == OVER_CAL && i == 4) || (fault == OVER_OBS && i == 21))
        quality_current->n0 = INT_MAX;
    smooth_current->t01 = (uint16_t)t[1];
    if (late_current) {
        late_current->t23a = (uint16_t)t[2];
        late_current->t23b = (uint16_t)t[3];
        late_current->t11a = (uint16_t)t[4];
        late_current->t11b = (uint16_t)t[5];
        late_current->d11a = 1100 + i;
        late_current->d11b = 1800 + i;
        late_current->flags |= 18;
        epoch_current->held11 = 48;
    }
}

/* Compilar la zona de prestamo y devolucion del bucle sin sustituir sus punteros. */
static void one_slot(int i)
{
    struct stats stat = {0}, *s = &stat;
    struct { const uint32_t *words; } b = {NULL};
    int cp = 0, applied_hz = anchor_schedule(i), grants_before = 0, crc_before = 0;
    int parsed_before = status_counts[0];
    float fallback_cfo = 0;
    bool valid_slot = true;
    struct phase_row *row = &rows[i];
    *row = (struct phase_row){.ok=1, .arm=(uint8_t)(phase_mode-2), .step=i ? 2 : 0,
                              .phase=(int8_t)(2*(phase_mode-2) + 4*(i & 1)), .dt=9000000 + i};
    phase_count = i + 1;
#include "schedule.inc"
#if OBSERVE
    memset(&anchor_run->work, 0xef, sizeof anchor_run->work);
#endif
#include "inspect.inc"
    assert(!quality_current && !smooth_current && !late_current && !epoch_current);
#if OBSERVE
    assert(!angle_current() && same_bytes(&anchor_run->work, sizeof anchor_run->work, 0));
    if (i < ANCHOR_CAL) assert(same_bytes(anchor_run->angles, sizeof anchor_run->angles, 0));
#endif
    guards();
}

/* Comparar incluso los resultados fallidos y las dos rondas de cada imagen. */
static void sweeps(void)
{
    for (int mode = 2; mode <= 3; mode++) {
        for (fault = 0; fault < RUNS; fault++) {
            setup(mode);
            int count = PHASE_CAPACITY - (fault == PARTIAL);
            for (int i = 0; i < count; i++) one_slot(i);
            assert(!ticks);
            printf("RUN %d %d\n", mode, fault);
            reporting = 1;
            span_report();
            reporting = 0;
            bool overflow = fault == OVER_CAL || fault == OVER_OBS;
            assert(sent == ((OBSERVE && !overflow && fault != PARTIAL) ? 96 : 0));
            assert(ticks == 2 * count + sent);
            assert(!anchor_run && !late_rows && phase_rows == rows && !quality_rows && !phase_count);
            assert(same_bytes(g_x1, QUALITY_BYTES, 0) && same_bytes(rows, sizeof rows, 0));
            assert(same_bytes((unsigned char *)g_x0 + LATE_OFFSET, LATE_BYTES, 0));
            assert(same_bytes(join_rows, sizeof join_rows, 0));
            guards();
        }
    }
}
int main(void)
{
#if OBSERVE
    observer_tests();
#endif
    sweeps();
    return 0;
}
