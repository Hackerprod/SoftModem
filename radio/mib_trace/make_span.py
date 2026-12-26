# SPDX-License-Identifier: AGPL-3.0-or-later
"""Genera SPAN con prediccion en once y dos inspecciones de la misma SI publica."""
from pathlib import Path
import sys

import epoch_phy
import make_epoch
from make_gap import once
import make_reuse
import span_bank
import span_phy


ASSIGNMENT = r"""/* Solo la reserva de ocho alterna por pareja. En once se reservan todos. */
static uint8_t epoch_assignment(int i)
{
    if (i < ANCHOR_CAL) return 0;
    const unsigned pair = (i - ANCHOR_CAL) / 2;
    const unsigned g = pair / 4, k = pair % 4;
    const unsigned parity = (k >> 1) ^ (g & 1U) ^ (phase_mode - 2);
    return (uint8_t)(late_arm(i) | (parity << 2));
}

"""


BANK = r"""    /* Siempre publicar los totales del barrido incluso si no hubo parejas. */
    printf("BANK shadow=@SHADOW@ n=%u ok=%u put=%u get=%u clear=%u err=%u cmp=%u bad=%u "
           "orig=%" PRIu64 " save=%" PRIu64 " load=%" PRIu64 " wipe=%" PRIu64 "\n",
           span_stats.n, span_stats.ok, span_stats.put, span_stats.get, span_stats.clear,
           span_stats.err, span_stats.cmp, span_stats.bad, span_stats.orig,
           span_stats.save, span_stats.load, span_stats.wipe);
    discard(&span_stats, sizeof span_stats);
"""


def report(shadow):
    """El modo queda fijo en la imagen y no modifica REUSE."""
    return once(BANK, '@SHADOW@', '1' if shadow else '0')


def _wire(original):
    """Conservar la serializacion y el CRC de EPOCH cambiando campos y versiones."""
    wire = span_phy.fields(original)
    wire = once(wire, 'l->flags > 63', 'l->flags > 31')
    wire = once(wire, 'round ? 130 : 2', 'round ? 131 : 3')
    wire = once(wire, 'EPOCH conserva', 'SPAN conserva')
    wire = once(wire, 'static void epoch_report(void)', 'static void span_report(void)')
    return wire.replace('X1', 'Y1').replace('x1_', 'y1_')


def instrument(staged, shadow=False):
    """Enlaza el banco solo en la pareja rapida que sigue a la decision principal."""
    required = (make_epoch.SCHEDULE, make_epoch.FINISH, make_reuse.report(False),
                'static void inspect_capture(', 'int len=esp_sdr_si_from_capture(',
                '    if (BATCH_ONLY) { a=fast5; b=fast6; }')
    if 'struct span_bank_stats' in staged or any(staged.count(s) != 1 for s in required):
        raise ValueError('Se requiere una aplicacion EPOCH con REUSE activo')
    staged = once(staged, epoch_phy.DECL, span_phy.DECL + '\n' + span_bank.DECL)
    staged = once(staged, make_epoch.ASSIGNMENT, ASSIGNMENT)
    pair = '''            fast5=batch_mask(words,burst_n,cp,cfo,5,&fallback);
            fast6=batch_mask(words,burst_n,cp,cfo,6,&fallback);'''
    if not (staged.index('static void inspect_capture(') <
            staged.index('int len=esp_sdr_si_from_capture(') < staged.index(pair) <
            staged.index('    if (BATCH_ONLY) { a=fast5; b=fast6; }')):
        raise ValueError('La pareja rapida debe seguir a la decision de SI')
    staged = once(staged, pair, '''            span_masks(words,burst_n,cp,cfo,&fallback,&fast5,&fast6);''')

    # No mezclar contadores de inicializacion o de un barrido anterior con el actual.
    startup = 'static void receive(long khz, int first_arm)\n{'
    staged = once(staged, startup, startup + '\n    discard(&span_stats, sizeof span_stats);')
    wire = Path(__file__).with_name('epoch_wire.inc').read_text(encoding='ascii')
    staged = once(staged, wire, _wire(wire))
    reuse = make_reuse.report(False)
    return once(staged, '    epoch_report();\n' + reuse,
                '    span_report();\n' + report(shadow) + reuse)


def span(source):
    """Mantiene la calibracion cruda y las 44 parejas de EPOCH."""
    return instrument(make_epoch.epoch(source))


def downlink(source, shadow=False):
    """Aplica el banco al final para conservar el demapeo de SI de ambas variantes."""
    pilots = span_phy.transform(make_epoch.downlink(source))
    return span_bank.transform(pilots, shadow=shadow)


def stage(generator, args, shadow=False):
    """Verifica los dos textos y su contrato compartido antes de escribir resultados."""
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
    stage(span, sys.argv[1:])
