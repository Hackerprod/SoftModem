# SPDX-License-Identifier: AGPL-3.0-or-later
"""Generar dos inspecciones de SI publica en una captura del PACED congelado."""
from itertools import combinations
from pathlib import Path
import sys

from make_confirm import DUAL_DL_SHA256, DUAL_SHA256, checked, encoded, source
from make_gap import once
from make_solo import fragment
from make_twin import section
import make_paced


COAST_SHA256 = '5ffed71d9cba0da41992e65f51474ddcb7fab9f01308efd0706f5ac97d967d8e'
COAST_DL_SHA256 = make_paced.PACED_DL_SHA256


def memory(app):
    """Prestar cada fila GAIN a C1 una vez comprobadas sus dos ponderaciones W."""
    marker = '/* Los campos originales de calidad y seguimiento se conservan en g_x1. */'
    app = once(app, marker, fragment('coast_types_fw.inc') + '\n' + marker)
    app = once(app, '    struct gain_row gains[PHASE_CAPACITY - ANCHOR_CAL];', '''    union {
        struct gain_row gains[PHASE_CAPACITY - ANCHOR_CAL];
        struct coast_row coast[PHASE_CAPACITY - ANCHOR_CAL];
    };''')
    app = once(app, section(app, '/* Alternar el orden dentro de la pareja',
                            '/* Prestar solo la fila de la inspeccion'), '')
    app = once(app, 'calibration[ANCHOR_CAL], equal[TWIN_SLOTS / 8];',
               'calibration[ANCHOR_CAL], arena[TWIN_SLOTS / 8];')
    app = once(app, 'offsetof(struct twin_storage, equal)', 'offsetof(struct twin_storage, arena)')
    app = once(app, '    bool prefix, equal, paired;', '''    bool prefix, equal, paired;
    struct cfi_pair vote, raw;
    int rc;
    unsigned five, six;''')
    app = once(app, '    *identity = twin_control(i);', '''    /* Cada primaria W verifica su propia copia antes del turbo. */
    *identity = true;''')
    app = once(app, '(!twin_control(i) || p->equal) && !join_state.current', 'p->equal && !join_state.current')
    return once(app, section(app, '/* Una respuesta negativa de solo_decode',
                             '/* Freeze the estimate from all valid pilot angles'), '')


def inspect(app):
    """Retener los votos de A hasta comparar y exigir relleno nulo en el lector local."""
    app = once(app, '    int status = sib_read(&stream, data, len * 8, NULL, NULL);',
               '''    int status = sib_read(&stream, data, len * 8, NULL, NULL);
    if (!status && (stream.pos < 0 || stream.pos > len * 8 ||
                    padding_or(data, stream.pos, len * 8))) status = 4;''')
    block = section(app, 'static void inspect_capture(', '/* Check known-good, truncated')
    current = once(block, '    if (rc) errors_cfi++;', '''    primary->rc = rc;
    primary->vote = vote;
    if (!rc) primary->raw = unscaled;
    if (rc) errors_cfi++;''')
    current = once(current, '    mask_bins[0][a]++;', '''    primary->five = a;
    primary->six = b;
    /* Mantener el fallo original en la fila sin indexar fuera del histograma. */
    if (a > 15 || b > 15) { a = b = 8; errors++; }
    mask_bins[0][a]++;''')
    current = once(current, '    if (len>0) {', '    if (len>0 && (size_t)len <= sizeof primary->payload) {')
    return once(app, block, current)


def sweep(app):
    """Mantener PH0 a PH7 y el reloj original. Solo A realimenta FOLLOW."""
    gain = section(app, '/* Conservar el patron de bits de cada flotante',
                   '/* Enumerar todos los campos. Nunca enviar relleno')
    app = once(app, gain, '')
    marker = 'static void read_cfi(struct stats *s, uint64_t frame, int sfn, int pci, double period)\n{'
    app = once(app, marker, gain + fragment('coast_pair_fw.inc') + '\n' + marker +
               '\n    struct coast_history history = {0};')
    app = once(app, '        int nominal = lround((double)offset * 15.36 / us);',
               '''        int nominal = measure ? (int)((8 * offset + 62) / 125) :
                                (int)lround((double)offset * 15.36 / us);''')
    marker = '        uint32_t begin_work=sdr_cycles32();'
    app = once(app, marker, marker + '''
        if (measure) {
            coast_pair(s, b.words, i, nominal, cp, fallback_cfo + applied_hz, valid_slot, &history);
            esp_sdr_dl_set_cfo(fallback_cfo);
            work_cycles += sdr_cycles32() - begin_work;
            continue;
        }''')
    app = once(app, section(app, '            if (measure && !row->grant) {',
                            '            /* A grant rejected before PDSCH'), '')
    app = once(app, '            if (anchor_run) twin_finish(i, valid, &primary);',
               '            if (anchor_run) coast_calibration(i, valid_slot, &primary, &history);')
    return once(app, '    scratch_close();', '    discard(&history, sizeof history);\n    scratch_close();')


def wire(app):
    """Reutilizar el enlace a Y1 y conservar las cuatro pausas de salida de PACED."""
    old = section(app, '/* Enumerar todos los campos. Nunca enviar relleno',
                  '/* Serializar los valores declarados en orden little endian')
    app = once(app, old, fragment('coast_wire_fw.inc') + '\n')
    previous = section(app, 'static bool twin_emit(', '/* Solo al final del barrido. Mantener todos los indices')
    current = previous.replace('T1', 'C1').replace('twin_emit', 'coast_emit').replace('twin_report', 'coast_report')
    current = once(current, 'packet[0] = round ? 130 : 2;', 'packet[0] = round ? 131 : 3;')
    current = once(current, 'gain_pack(packet + 8 + sizeof(struct gain_row) * k, &anchor_run->gains[t]);',
                   'coast_pack(packet + 8 + sizeof(struct coast_row) * k, &anchor_run->coast[t]);')
    current = once(current, 'data->equal[t / 8]', 'data->arena[t / 8]')
    current = once(current, section(current, '        bool owned = false;', '        for (unsigned round'),
                   '''        struct coast_history history = {0};
        for (int i = 0; i < PHASE_CAPACITY; i++) {
            if (!coast_valid(i, &history)) {
                errors++;
                if (i < ANCHOR_CAL) {
                    twin_data()->calibration[i] = TWIN_FAULT;
                } else {
                    const int t = i - ANCHOR_CAL;
                    struct coast_row *r = &anchor_run->coast[t];
                    if (!phase_rows[i].work) {
                        /* Ninguna fila GAIN parcial se envia como geometria de B. */
                        *r = (struct coast_row){
                            .rv = UINT8_MAX, .phase = 2 * (phase_mode - 2) + 4 * (i & 1),
                            .flags = (coast_first(i, join_inverse) ? COAST_FIRST : 0) |
                                     (twin_control(i) ? COAST_IDENTITY : 0)
                        };
                        twin_data()->state[t] = TWIN_FAULT | (TWIN_FAULT << 4);
                    }
                    r->flags |= COAST_ERROR;
                }
            }
        }
        discard(&history, sizeof history);
''')
    app = once(app, previous, current)
    return once(app, '    twin_report();', '    coast_report();')


def coast(text):
    """Rechazar toda desviacion de PACED antes de instalar el contraste emparejado."""
    app = make_paced.paced(text)
    checked(encoded(app), make_paced.PACED_SHA256, 'PACED app_main.c')
    app = wire(sweep(inspect(memory(app))))
    if app.count('vTaskDelay(PACED_TICKS);') != 4 or app.count('solo_decode(') != 1:
        raise ValueError('Pausas o numero de llamadas incompatibles con COAST')
    return app


def downlink(text):
    """No cambiar un solo byte de la cadena de recepcion de PACED."""
    dl = make_paced.downlink(text)
    checked(encoded(dl), make_paced.PACED_DL_SHA256, 'PACED dl_rar.c')
    return dl


def stage(args):
    """Validar nombres, alias, entradas y ambas huellas antes de escribir."""
    paths = [Path(arg).resolve() for arg in args]
    existing = [path for path in paths if path.exists()]
    if (len(paths) != 4 or len(set(paths)) != 4 or
            (paths[0].name, paths[1].name) != ('dual.c', 'dual-dl.c') or
            any(a.samefile(b) for a, b in combinations(existing, 2))):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    src, dl, dst, dst_dl = paths
    for target in (dst, dst_dl):
        if not target.parent.is_dir() or (target.exists() and not target.is_file()):
            raise ValueError('Destino no disponible para COAST')
    app = coast(source(src, DUAL_SHA256))
    phy = downlink(source(dl, DUAL_DL_SHA256))
    app_bytes = checked(encoded(app), COAST_SHA256, 'COAST app_main.c')
    dl_bytes = checked(encoded(phy), COAST_DL_SHA256, 'COAST dl_rar.c')
    dst.write_bytes(app_bytes)
    dst_dl.write_bytes(dl_bytes)


if __name__ == '__main__':
    stage(sys.argv[1:])
