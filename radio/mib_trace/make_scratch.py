# SPDX-License-Identifier: AGPL-3.0-or-later
"""Conserva SPAN con tres reservas independientes despues de construir REG."""
from pathlib import Path
import sys

from make_gap import once
import make_span
import scratch_bank
import span_bank
import span_phy


POOL = r"""    /* Informar tambien los barridos que no llegaron a read_cfi. */
    printf("POOL calls=%u got=%u freed=%u bytes=%u err=%u ready=%u "
           "setup=%" PRIu64 " close=%" PRIu64 "\n",
           scratch_stats.calls, scratch_stats.got, scratch_stats.freed, scratch_stats.bytes,
           scratch_stats.err, scratch_stats.ready, scratch_stats.setup, scratch_stats.close);
    discard(&scratch_stats, sizeof scratch_stats);
"""


def instrument(text, shadow=False):
    """Abrir solo tras REG y cerrar en la salida unica despues de unir los trabajos."""
    text = once(text, span_bank.DECL, span_bank.DECL + scratch_bank.DECL)
    entry = 'static void read_cfi(struct stats *s, uint64_t frame, int sfn, int pci, double period)\n{'
    finish = '    join_reset();\n    if (join_soft) {'
    if not (text.index('s->regs = esp_sdr_cell_regs_build(') <
            text.index('if (s->regs) read_cfi(') and
            text.index(entry) < text.index('    int attempts = directed ? 36 : 12;') <
            text.index(finish) < text.index('\nstruct trace {')):
        raise ValueError('Secuencia de adquisicion de SPAN inesperada')
    text = once(text, entry, entry + '\n    scratch_open();')
    text = once(text, finish, '    join_reset();\n    scratch_close();\n    if (join_soft) {')
    start = 'static void receive(long khz, int first_arm)\n{'
    text = once(text, start, start + '\n    discard(&scratch_stats, sizeof scratch_stats);')
    before = '    span_report();\n'
    bank = make_span.report(shadow)
    return once(text, before + bank, before + POOL + bank)


def scratch(source):
    """Mantiene las ocho posiciones iniciales y las 44 parejas de SPAN."""
    return instrument(make_span.span(source))


def downlink(source, shadow=False):
    """El procesamiento y las comprobaciones de tonos proceden de SPAN."""
    return scratch_bank.transform(make_span.downlink(source, shadow=shadow), source)


def stage(generator, args, shadow=False):
    """Validar las dos interfaces y el modo antes de escribir los destinos."""
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in args)
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    main_text = generator(src.read_text(encoding='utf8'))
    dl_text = downlink(dl.read_text(encoding='utf8'), shadow=shadow)
    for text in (main_text, dl_text):
        for decl in (span_phy.DECL, span_bank.DECL, scratch_bank.DECL):
            if text.count(decl) != 1:
                raise ValueError('Falta la interfaz comun de SCRATCH')
    if main_text.count(POOL + make_span.report(shadow)) != 1 or 'parity11' in main_text:
        raise ValueError('El informe no coincide con el modo de SCRATCH')
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')


if __name__ == '__main__':
    stage(scratch, sys.argv[1:])
