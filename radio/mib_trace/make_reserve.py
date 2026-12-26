# SPDX-License-Identifier: AGPL-3.0-or-later
"""Mantiene SPAN y reserva el propio decodificador desde el arranque RX."""
from pathlib import Path
import sys

from make_gap import once
import make_span
from make_span import report, span as reserve
import span_bank
import span_phy


STORAGE = r"""typedef int16_t span_tones[3][2 * NUSED];
#if CONFIG_LTE_PHY_ANY_CELL
/* Una sola reserva interna. SI termina antes de prestar las tres rejillas. */
static _Alignas(16) union {
    srsran_tdec_t decoder;
    span_tones tones;
} span_rx;
_Static_assert(sizeof span_rx == sizeof(srsran_tdec_t),
               "Tamano inesperado de la reserva RX");
#endif"""


def downlink(source, shadow=False):
    """Cambia solo la reserva y los dos accesos al bloque ya instrumentado."""
    text = make_span.downlink(source, shadow=shadow)
    text = once(text, '''static void *span_rx_decoder;
typedef int16_t span_tones[3][2 * NUSED];''', STORAGE)
    text = once(text, '''\tif (!span_rx_decoder)
\t\tspan_rx_decoder = aligned_alloc(16, (sizeof(*control.decoder) + 15U) & ~(size_t)15U);
\tcontrol.decoder = span_rx_decoder;''', '\tcontrol.decoder = &span_rx.decoder;')
    # Sin reserva utilizable ambas mascaras conservan la ruta original y el fallo.
    text = once(text, '''    if (span_rx_decoder && (uintptr_t)span_rx_decoder % 16U == 0)
        loan.tones = span_rx_decoder;
    else
        loan.failed = true;''', '''#if CONFIG_LTE_PHY_ANY_CELL
    if ((uintptr_t)&span_rx % 16U == 0)
        loan.tones = &span_rx.tones;
#endif
    if (!loan.tones)
        loan.failed = true;''')
    if 'span_rx_decoder' in text or text.count('sizeof(span_tones) == 7200 && '
                                               'sizeof(srsran_tdec_t) >= sizeof(span_tones)') != 1:
        raise ValueError('Reserva o comprobacion de las tres rejillas incompatible')
    return text


def stage(generator, args, shadow=False):
    """Conserva los controles de SPAN antes de escribir ambas unidades."""
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in args)
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    main_text = generator(src.read_text(encoding='utf8'))
    dl_text = downlink(dl.read_text(encoding='utf8'), shadow=shadow)
    for text in (main_text, dl_text):
        if text.count(span_phy.DECL) != 1 or text.count(span_bank.DECL) != 1:
            raise ValueError('Falta la interfaz comun de SPAN')
    if main_text.count(report(shadow)) != 1 or 'parity11' in main_text:
        raise ValueError('El informe no coincide con el modo de SPAN')
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')


if __name__ == '__main__':
    stage(reserve, sys.argv[1:])
