# SPDX-License-Identifier: AGPL-3.0-or-later
"""Observa signos de la primera lectura sin cambiar las decisiones de SCRATCH."""
from pathlib import Path
import sys

from make_gap import once
import make_scratch


DECL = """static void truth_begin(void);
static void truth_observe(const uint8_t *payload, int len, bool prefix, bool parsed);
static void truth_confirm(int i);

"""


def instrument(text):
    """Conservar las ventanas de JOIN y el orden de los dos informes de SCRATCH."""
    if any(mark in text for mark in ('truth_', 'TR1 ', 'TR1END')):
        raise ValueError('TRUTH ya esta presente')
    # La lectura solo es valida mientras JOIN conserva el primer vector sin modificar.
    anchors = (
        '        memcpy(join_soft, demi, n * sizeof *demi);',
        '        join_state.k = k;',
        '    } else if (join_state.k == k) {',
        '            int32_t sum = (int32_t)demi[p] + join_soft[p];',
        '        j->used = 1;',
        'static void inspect_capture(',
        '    if (rc) join_state.current = NULL;',
        '    int len=esp_sdr_si_from_capture(',
        '        join_rows[phase_count - 1].trust = !rc && len >= 0 && g != 0 &&\n'
        '            (unsigned)g == choice && !b && !((a | b | fast5 | fast6) & 8U);',
        '        int prefix=sib1_cell(payload,len,&info)==0;',
        '        int before=status_counts[0];',
        '        inspect_si(payload,len);',
        '        prefix_mismatch+=prefix!=(status_counts[0]>before);',
        '    discard(payload,sizeof(payload));',
        '        discard(late_rows, LATE_BYTES);',
        '        bool valid_slot = j && turn >= 0 && t > frame &&\n'
        '                          row->phase == 2 * row->arm + 4 * (i & 1);',
        '        if (valid_slot && j->mix && join_soft) {',
        '            } else if (join_state.k && row->step == 2 && row->dt > 0 &&\n'
        '                       absolute - join_state.first_frame == 4 &&\n'
        '                       absolute / 8 == join_state.first_frame / 8) {\n'
        '                join_state.current = j;',
        '        inspect_capture(s,b.words,cp,fallback_cfo + applied_hz);',
        '            bool valid = valid_slot && row->rv == join_rv(row->phase) && j->trust;',
        '            j->accepted = valid && row->crc && row->uper;',
        '            if ((i & 1) || !valid || row->crc) join_reset();',
        '    scratch_close();',
        '        join_soft = NULL;',
        '        if (stop_mib_after_si) break;',
        'static void y1_le(',
        'static void span_report(void)',
        '    span_report();',
    )
    if any(text.count(marker) != 1 for marker in anchors):
        raise ValueError('Falta una etapa unica de SCRATCH')
    positions = [text.index(marker) for marker in anchors]
    if positions != sorted(positions):
        raise ValueError('Orden de captura o vida de los datos inesperado')

    def after(marker, extra):
        """Anadir una observacion conservando la instruccion original."""
        nonlocal text
        text = once(text, marker, marker + '\n' + extra)

    entry = 'static void inspect_capture('
    text = once(text, entry, DECL + entry)
    after('        discard(late_rows, LATE_BYTES);', '        truth_begin();')
    after('        prefix_mismatch+=prefix!=(status_counts[0]>before);',
          '        truth_observe(payload, len, prefix, status_counts[0] > before);')
    after('            j->accepted = valid && row->crc && row->uper;',
          '            truth_confirm(i);')
    source = Path(__file__).with_name('truth_observe.inc').read_text(encoding='ascii')
    report = '/* Solo al final del barrido. Mantener todos los indices aun ante fallos de salida. */'
    text = once(text, report, source + '\n' + report)
    text = once(text, '    span_report();', '    truth_report();\n    span_report();')
    # La cesion entre grupos incluye el cambio de ronda y queda fuera de los tiempos.
    loop = '''            for (int i = 0; i < phase_count; i++)
                if (!y1_emit(i, round)) errors++;'''
    return once(text, loop, '''            for (int i = 0; i < phase_count; i++) {
                if (!y1_emit(i, round)) errors++;
                if ((i & 3) == 3 && (!round || i + 1 < phase_count)) vTaskDelay(1);
            }''')


def truth(source):
    """Partir de SCRATCH sin modificar la ruta de procesamiento de enlace descendente."""
    return instrument(make_scratch.scratch(source))


if __name__ == '__main__':
    make_scratch.stage(truth, sys.argv[1:])
