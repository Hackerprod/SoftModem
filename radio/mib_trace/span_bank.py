# SPDX-License-Identifier: AGPL-3.0-or-later
"""Presta tres rejillas de control solo entre dos mascaras de la misma captura."""

from make_gap import once
import make_dual_phy
import reuse_phy


DECL = r"""
struct span_bank_stats {
    unsigned n, ok, put, get, clear, err, cmp, bad;
    uint64_t orig, save, load, wipe;
};
extern struct span_bank_stats span_stats;
void span_masks(const uint32_t *words, int n, int start, float cfo,
                unsigned *fallback, unsigned *five, unsigned *six);
"""


DEMOD = ('static __attribute__((noclone)) void demod_full_symbol('
         'const uint32_t *w, int nw, int start, int osym, cplxf *td, bool fast)')

WRAPPER = r"""
/* Las llamadas independientes nunca reciben ni conservan una rejilla. */
static inline void demod_full_symbol(const uint32_t *w, int nw, int start,
                                     int osym, cplxf *td, bool fast)
{
    span_demod(w, nw, start, osym, td, fast, NULL);
}
"""


BANK = r"""
#define SPAN_SHADOW @SHADOW@
struct span_bank_stats span_stats;

/* Solo la reserva alineada del decodificador RX. La arena no se presta.
 * El siguiente inicio del turbo reinicializa su propio bloque. */
static void *span_rx_decoder;
typedef int16_t span_tones[3][2 * NUSED];
struct span_loan {
    span_tones *tones;
    unsigned saved, loaded;
    bool failed;
};
enum { SPAN_ALL = 7U, SPAN_CHUNK = 30 };
_Static_assert(NUSED == 600 && NFFT == 1024 && (NUSED / 2) % SPAN_CHUNK == 0 &&
               sizeof(cplxf) == 2 * sizeof(float), "Unexpected SPAN geometry");
_Static_assert(sizeof(span_tones) == 7200 && sizeof(srsran_tdec_t) >= sizeof(span_tones),
               "Insufficient SPAN storage");

/* No mover accesos de memoria a traves de los extremos de cada medida. */
static inline uint32_t span_stamp(void)
{
    __asm__ volatile ("" ::: "memory");
    uint32_t value = sdr_cycles32();
    __asm__ volatile ("" ::: "memory");
    return value;
}

/* Dos mitades en el orden de grid_at. La FFT aun esta en enteros. */
static void span_save(int16_t *dst, const int16_t *src)
{
    const uint32_t tick = span_stamp();
    memcpy(dst, src + 2 * (NFFT - NUSED / 2), NUSED * sizeof(*dst));
    memcpy(dst + NUSED, src + 2, NUSED * sizeof(*dst));
    span_stats.save += (uint32_t)(span_stamp() - tick);
    span_stats.put++;
}

/* Escribir las mismas posiciones en ambos modos. La sombra guarda y
 * repone cada tramo original antes de entregar la FFT a pilotos y REG. */
static void span_restore(cplxf *fft, const int16_t *src)
{
#if SPAN_SHADOW
    _Alignas(16) cplxf original[SPAN_CHUNK];
#endif
    for (int k = 0; k < NUSED; k += SPAN_CHUNK) {
        const int bin = k < NUSED / 2 ? NFFT - NUSED / 2 + k : 1 + k - NUSED / 2;
        cplxf *dst = fft + bin;
#if SPAN_SHADOW
        memcpy(original, dst, sizeof original);
#endif
        const uint32_t tick = span_stamp();
        float *out = (float *)dst;
        for (int i = 0; i < 2 * SPAN_CHUNK; i++)
            out[i] = (float)src[2 * k + i] * CONTROL_GRID_SCALE;
        span_stats.load += (uint32_t)(span_stamp() - tick);
#if SPAN_SHADOW
        for (int i = 0; i < SPAN_CHUNK; i++) {
            span_stats.bad += memcmp(original + i, dst + i, sizeof(*dst)) != 0;
            span_stats.cmp++;
        }
        memcpy(dst, original, sizeof original);
#endif
    }
#if SPAN_SHADOW
    batch_erase(original, sizeof original);
#endif
    span_stats.get++;
}

/* La mascara independiente y los fallos conservan la ruta original.
 * No consumir un solo simbolo de una pareja incompleta. */
static void span_fft(struct span_loan *loan, int sf, const uint32_t *words,
                     int n, int start, int symbol, cplxf *fft)
{
    const unsigned bit = 1U << symbol;
    if (!loan || loan->failed || !loan->tones ||
            (sf == 5 && (loan->saved & bit)) ||
            (sf == 6 && (loan->saved != SPAN_ALL || (loan->loaded & bit)))) {
        if (loan) loan->failed = true;
        demod_full_symbol(words, n, start, symbol, fft, true);
        return;
    }
    int16_t *tones = (*loan->tones)[symbol];
    if (sf == 5) {
        span_demod(words, n, start, symbol, fft, true, tones);
        loan->saved |= bit;
        return;
    }
#if SPAN_SHADOW
    const uint32_t tick = span_stamp();
    demod_full_symbol(words, n, start, symbol, fft, true);
    span_stats.orig += (uint32_t)(span_stamp() - tick);
#endif
    span_restore(fft, tones);
    loan->loaded |= bit;
}

"""


MASK = ('unsigned batch_mask(const uint32_t *words, int n, int start, float cfo, '
        'int sf, unsigned *fallback)')

PAIR = r"""
/* Las pruebas independientes de control siguen calculando sus propias FFT. */
@MASK@
{
    return span_batch(words, n, start, cfo, sf, fallback, NULL);
}

/* El llamante ya termino SI. Cada mascara espera a su trabajador antes
 * de volver. Una sola salida borra los tres bancos aun tras un fallo. */
void span_masks(const uint32_t *words, int n, int start, float cfo,
                unsigned *fallback, unsigned *five, unsigned *six)
{
    struct span_loan loan = {0};
    const unsigned bad_before = span_stats.bad;
    span_stats.n++;
    if (span_rx_decoder && (uintptr_t)span_rx_decoder % 16U == 0)
        loan.tones = span_rx_decoder;
    else
        loan.failed = true;
    *five = span_batch(words, n, start, cfo, 5, fallback, &loan);
    *six = span_batch(words, n, start, cfo, 6, fallback, &loan);
    if (loan.tones) {
        const uint32_t tick = span_stamp();
        batch_erase(loan.tones, sizeof(*loan.tones));
        span_stats.wipe += (uint32_t)(span_stamp() - tick);
        span_stats.clear++;
        loan.tones = NULL;
    }
    if (!loan.failed && loan.saved == SPAN_ALL && loan.loaded == SPAN_ALL &&
            span_stats.bad == bad_before && !((*five | *six) & 8U))
        span_stats.ok++;
    else
        span_stats.err++;
}
"""


def transform(text: str, shadow: bool) -> str:
    """Exige el camino REUSE activo y conserva cada validacion y espera de DUAL."""
    if not isinstance(shadow, bool):
        raise TypeError('Expected a boolean shadow flag')
    if 'span_masks(' in text or text.count(reuse_phy.DECL) != 1:
        raise ValueError('Expected REUSE without SPAN banks')
    # El factor de reconstruccion debe ser el mismo que el de la ruta rapida.
    widen = (r"""		const int e = 5;
		fft1024_fwd_sc16(d16);
		/* Widen from the end so each int16 is read before it is overwritten. */
		const float outsc = (float)(1U << (14 - e)) * (1.0f / 16.0f);
		for (int k = 2 * NFFT - 1; k >= 0; k--) tr[k] = (float)d16[k] * outsc;""")
    if text.count('#define CONTROL_GRID_SCALE 32.0f') != 1:
        raise ValueError('Unexpected control grid scale')
    entry = DEMOD.replace('demod_full_symbol(', 'span_demod(')[:-1] + ', int16_t *snapshot)'
    text = once(text, DEMOD, 'static void span_save(int16_t *dst, const int16_t *src);\n\n' + entry)
    fft = 'fft1024_fwd_sc16(d16);'
    text = once(text, widen, once(widen, fft, fft + '\n\t\tif (snapshot) span_save(snapshot, d16);'))
    marker = '\n/* demod_full_symbol(fast) without the widen:'
    text = once(text, marker, WRAPPER + marker)

    # Elevar solo el puntero estable. Se conserva una sola asignacion en SI.
    allocation = ('\tstatic void *decoder;\n'
                  '\tif (!decoder) decoder = aligned_alloc(16, (sizeof(*control.decoder) + 15U) '
                  '& ~(size_t)15U); /* as the banks */\n\tcontrol.decoder = decoder;')
    text = once(text, allocation, '''\tif (!span_rx_decoder)
\t\tspan_rx_decoder = aligned_alloc(16, (sizeof(*control.decoder) + 15U) & ~(size_t)15U);
\tcontrol.decoder = span_rx_decoder;''')

    # Reemplazar solo las tres lecturas. Los REG y el trabajo paralelo son comunes.
    original = (reuse_phy.PREPARE + reuse_phy.ACTIVE_FFT + reuse_phy.GATHER +
                reuse_phy.ACTIVE_REG + reuse_phy.FINISH + make_dual_phy.PARALLEL)
    shared = original
    for symbol in ('1', '0', 'symbol'):
        shared = once(shared, f'demod_full_symbol(words, n, start, {symbol}, fft, true);',
                      f'span_fft(loan, sf, words, n, start, {symbol}, fft);')
    text = once(text, original, shared)
    marker = '\noriginal:\n    if (row) row->fail++;'
    text = once(text, marker, marker + '\n    if (loan) loan->failed = true;')
    bank = once(BANK, '@SHADOW@', str(int(shadow)))
    signature = 'static ' + MASK[:-1].replace('batch_mask(', 'span_batch(') + ', struct span_loan *loan)'
    text = once(text, MASK + ';\n' + MASK + '\n{',
                DECL + bank + MASK + ';\n' + signature + '\n{')
    end = '    batch_release();\n    return mask;\n}\n'
    return once(text, end, end + once(PAIR, '@MASK@', MASK))
