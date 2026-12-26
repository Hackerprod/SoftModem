# SPDX-License-Identifier: AGPL-3.0-or-later
"""Genera TWIN a partir de DUAL con GAIN y SOLOARENA verificados por separado."""
from itertools import combinations
from pathlib import Path
import sys

from make_confirm import DUAL_DL_SHA256, DUAL_SHA256, checked, encoded, source
from make_gap import once
import make_gain
from make_solo import fragment
import make_soloarena


TWIN_SHA256 = 'aea46c56d460b14fa52ecf07947034b718cbbfbb17e28abf820808966433accb'
TWIN_DL_SHA256 = 'e383dd227741450274d0a85ebb393f0b2d51f5ef7de57fe4542224ffaeb32bc1'



def section(text, first, end):
    """Exigir un anclaje univoco aun en los fragmentos que se reutilizan."""
    if text.count(first) != 1:
        raise ValueError('Anclaje de TWIN ausente o repetido ' + first)
    start = text.index(first)
    return text[start:text.index(end, start + len(first))]


def contract():
    """Compartir los tipos y el origen de reserva de SOLOARENA entre ambos C."""
    return fragment('soloarena_types.inc') + '\n' + fragment('twin_types.inc') + '\n'


def schedule(app):
    """Conservar la primera referencia de la cuadricula aun si se pierde un plazo."""
    app = once(app, '    uint64_t prior_step=0, step=0, prior_t=0, prior_at=0;',
               '    uint64_t first_step=0, prior_step=0, step=0, prior_t=0, prior_at=0;')
    app = once(app, '''            if (i) {
                uint64_t minimum = prior_step + (phase_rows[i-1].arm == row->arm ? 2 : 3);
                if (step < minimum) step = minimum;
            }''', '''            if (i) {
                /* projected_at ya excluye los instantes caducados. */
                uint64_t minimum = j ? first_step + twin_grid(i) :
                                   prior_step + (phase_rows[i-1].arm == row->arm ? 2 : 3);
                if (minimum <= prior_step) minimum = prior_step + 1;
                if (step < minimum) step = minimum;
            }''')
    marker = '            double grid_period = 2 * frame_cycles * (1.0 + ppb * 1e-9);'
    app = once(app, marker, '''            if (!i) first_step = step;
            else if (anchor_run && step != first_step + twin_grid(i))
                anchor_run->transport_error = 1;
''' + marker)
    # Los acumulados pueden superar INT32_MAX. Los deltas locales siguen
    # siendo diferencias modulares sin signo de intervalos individuales.
    app = once(app, 'grid_links, si_cycles, mask_cycles, work_cycles;',
               'grid_links, si_cycles, mask_cycles;\nstatic uint64_t work_cycles, wait_ticks;')
    app = once(app, 'probes_run, wait_ticks, plan_ticks;', 'probes_run, plan_ticks;')
    app = once(app, 'mask=%u work=%u mhz=%u', 'mask=%u work=%" PRIu64 " mhz=%u')
    app = once(app, 'probes=%u wait=%u project=%u', 'probes=%u wait=%" PRIu64 " project=%u')
    app = once(app, 'grid_links=grid_skips=grid_bad=si_cycles=mask_cycles=work_cycles=0;',
               'grid_links=grid_skips=grid_bad=si_cycles=mask_cycles=0;\n    work_cycles=0;')
    app = once(app, 'cp_ticks=pss_ticks=crs_ticks=probes_run=wait_ticks=plan_ticks=0;',
               'cp_ticks=pss_ticks=crs_ticks=probes_run=plan_ticks=0;\n    wait_ticks=0;')
    app = once(app, '        work_cycles+=sdr_cycles32()-begin_work;\n', '')
    return app


def twin(text):
    """Mantener los pilotos de GAIN y tomar la salida primaria como en SOLOARENA."""
    app = make_gain.gain(text)
    checked(encoded(app), make_gain.GAIN_SHA256, 'GAIN app_main.c')
    solo = make_soloarena.soloarena(text)
    checked(encoded(solo), make_soloarena.SOLOARENA_SHA256, 'SOLOARENA app_main.c')
    app = once(app, '/* Las dos posiciones de cada pareja comparten brazo aun si la primera falta. */',
               '/* Alternar el orden dentro de la pareja aunque falte una lectura. */')
    app = once(app, '''    unsigned j = (unsigned)(i - ANCHOR_CAL) / 2;
    return (((j & 3U) == 1 || (j & 3U) == 2) ^ inv) ? GAIN_PLAN : 0;''',
               '''    if (i < ANCHOR_CAL || i >= PHASE_CAPACITY) return 0;
    const unsigned t = i - ANCHOR_CAL, j = t / 2;
    return (((j & 3U) == 1 || (j & 3U) == 2) ^ inv ^ (t & 1U)) ? GAIN_PLAN : 0;''')
    app = once(app, '/* The payload capacity includes CRC. Only the first deinterleaved block is held. */',
               '/* La capacidad del bloque incluye el CRC. */')
    app = once(app, section(app, '/* Tras los sondeos y el MIB, reservar', 'static struct join_result {'),
               contract() + fragment('twin_memory.inc') + '\n')
    app = once(app, section(app, '/* Called only on public SF5 with an active inspection',
                            '/* Freeze the estimate from all valid pilot angles'),
               fragment('twin_pair.inc') + '\n')
    # Mantener las mascaras y la validacion primaria de SOLOARENA sin exportar bytes.
    inspection = ('static void inspect_capture(', '/* Check known-good, truncated')
    capture = section(solo, *inspection).replace('solo_primary', 'twin_primary')
    capture = capture.replace('solo_active', 'twin_active')
    app = once(app, section(app, *inspection), capture)
    app = once(app, section(app, '    /* Fast SI skips pss_cfi.', '    int attempts = directed'),
               '''    /* Solo al terminar la adquisicion se pueden prestar ambos bancos. */
    if (plan == 2 && (phase_mode == 2 || phase_mode == 3)) {
        anchor_run = (struct anchor_sweep *)(void *)g_x1;
        discard(anchor_run, QUALITY_BYTES);
        quality_rows = anchor_run->rows;
        struct twin_storage *data = twin_data();
        discard(data, sizeof *data);
        join_soft = data->circular;
        late_rows = data->late;
    }
''')
    app = once(app, 'struct late_row *late_slot = measure ? &late_rows[i] : NULL;',
               'struct late_row *late_slot = measure ? twin_late(i) : NULL;')
    app = once(app, '*j = (struct join_result){.mix = 1};',
               '*j = (struct join_result){.mix = !post_cal};')
    app = schedule(app)
    app = once(app, '        inspect_capture(s,b.words,cp,fallback_cfo + applied_hz);',
               '''        struct twin_primary primary = {.iteration = UINT32_MAX};
        inspect_capture(s,b.words,cp,fallback_cfo + applied_hz, &primary, anchor_run != NULL);''')
    marker = '            if ((i & 1) || !valid || row->crc) join_reset();\n        }'
    app = once(app, marker, '''            if (anchor_run) twin_finish(i, valid, &primary);
''' + marker + '''
        discard(&primary, sizeof primary);
        work_cycles+=sdr_cycles32()-begin_work;''')
    app = once(app, '        discard(join_soft, JOIN_VALUES * sizeof *join_soft);',
               '        discard(join_soft, sizeof twin_data()->circular);')
    # Y1 conserva sus campos y su CRC. La calibracion se representa sin indexar LATE.
    marker = 'static bool y1_pack(uint8_t out[Y1_BYTES], int i, unsigned round)\n{'
    app = once(app, marker, marker + '''
    if (!out || i < 0 || i >= PHASE_CAPACITY || round > 1) return false;''')
    app = once(app, '    const struct late_row *l = &late_rows[i];',
               '    const struct late_row *l = twin_read_late(i);\n    if (!l) return false;')
    gain_wire = fragment('gain_wire.inc')
    fields = section(gain_wire, '/* Conservar el patron de bits', '/* Encadenar primero')
    fields = once(fields, 'int t = late_rows[i].t11b;', 'int t = twin_read_late(i)->t11b;')
    fields = once(fields, '(r->flags & ~GAIN_MASK) || outside < 0 ||',
                  '''outside < 0 ||
        ((r->flags & GAIN_CLIP_W ? 0 : r->clip_w) +
         (r->flags & GAIN_NEW ? 0 : r->added)) > outside ||''')
    app = once(app, gain_wire, fields + fragment('twin_wire.inc'))
    app = once(app, '    gain_report();', '    twin_report();')
    return once(app, '    if (late_rows) discard(late_rows, LATE_BYTES);',
                '    if (late_rows) discard(twin_data(), sizeof *twin_data());')


def dematch(dl):
    """Derivar los dos recorridos de los mismos componentes dentro del bucle de GAIN."""
    marker = 'static int pdsch_decode(const uint32_t* words, int n, int start, int subframe, int rb_start,'
    dl = once(dl, marker, '#include "srsran/phy/fec/cbsegm.h"\n' + contract() +
              fragment('twin_dematch.inc') + '\n' + marker)
    mark = '\tsize_t rate_buffer_end = pusch_arena_mark();'
    dl = once(dl, mark, mark + '''
    /* La via medida no reserva nada adicional en la arena. Calibrar con
     * un solo acumulador y el mismo control de dimensiones y centinela. */
    struct twin_rate rate = {0};
    if (smt) {
        bool identity = false;
        int16_t *other = gain ? twin_buffer(&identity) : NULL;
        if ((gain && !other) || (uintptr_t)wb % 16 ||
            rate_buffer_end != sizeof *wb * (3 * Kp_ + 32) ||
            !twin_prepare(&rate, K, E, rv, wb, 3 * Kp_ + 32,
                          other, gain ? TWIN_NCB : 0, identity)) return -EINVAL;
    }''')
    dl = once(dl, '\tfor (int i=0;i<Ncb;i++) wb[i]=(int16_t)10000;',
              '''    if (smt) {
        if (rate.ncb != Ncb || rate.n != outlen || rate.jp != jp) return -EINVAL;
    } else {
        for (int i = 0; i < Ncb; i++) wb[i] = (int16_t)10000;
    }''')
    # Fuera del barrido instrumentado se conserva la ruta previa de un solo vector.
    begin = '                if (gain) llr = gain_quant(gain, llr, weight, in_tail);\n'
    old = section(dl, begin, '\t\t\t\tkidx_in++;')
    plain = once(old, begin, '')
    plain = once(plain, '                        if (smt) goto demap_done;', '                        goto demap_done;')
    dl = once(dl, old, '''                if (smt) {
                    if (!twin_push(&rate, gain, gap, llr, weight, in_tail)) goto demap_done;
                } else {
''' + ''.join('    ' + line for line in plain.splitlines(True)) + '                }\n')
    dl = once(dl, 'demap_done:;\n', '''demap_done:;
    if (smt) {
        batch_erase(seqblk, sizeof seqblk);
        batch_erase(&sq, sizeof sq);
    }
''')
    old = section(dl, '\tfor (int i=0;i<outlen/3;i++){', '\tdemi = wb;')
    dl = once(dl, old, '''    if (smt) {
        bool equal = false;
        if (rate.seen != kidx_in || !twin_unpack(&rate, demi, outlen + 16, &equal) ||
            (gain && !twin_inputs(K, rv, equal))) return -EDOM;
    } else {
''' + ''.join('    ' + line for line in old.splitlines(True)) + '    }\n')
    return dl


def downlink(text):
    """Conservar el turbo y las reservas de SOLOARENA con la ecualizacion de GAIN."""
    dl = make_gain.downlink(text)
    checked(encoded(dl), make_gain.GAIN_DL_SHA256, 'GAIN dl_rar.c')
    solo = make_soloarena.downlink(text)
    checked(encoded(solo), make_soloarena.SOLOARENA_DL_SHA256, 'SOLOARENA dl_rar.c')
    dl = dematch(dl)
    first = ('\tdemi = wb;', '    if (smt && !quality->invalid')
    primary = section(solo, *first)
    reserved = section(primary, '/* SPDX-License-Identifier:', '    int result = tdec ?')
    if reserved != fragment('soloarena_primary.inc'):
        raise ValueError('Cambio la reserva original de SOLOARENA')
    dl = once(dl, section(dl, *first), primary)
    # Una sola reserva propia, con alternativa temporal si SI no la obtiene.
    si = ('int si_used_cfi, si_used_rv;', 'static struct pusch_workspace msg4_turbo_workspace')
    observer = section(solo, *si)
    observer = once(observer, '\tif (ret != 1 || !cfi) return ret < 0 ? ret : 0;',
                    '''    if (ret != 1 || !cfi) {
        if (sf == 5 && quality_current) twin_release(&control, &grant);
        return ret < 0 ? ret : 0;
    }''')
    observer = once(observer, '        if (control.gap) gap_session.pre++;',
                    '''        if (control.gap) gap_session.pre++;
        if (sf == 5 && quality_current) twin_release(&control, &grant);''')
    observer = once(observer,
                    '\treturn ret < 0 ? ret : crc ? grant.K / 8 - ESP_SDR_RAR_CRC_BYTES : 0;',
                    '''    const int result = ret < 0 ? ret : crc ? grant.K / 8 - (int)ESP_SDR_RAR_CRC_BYTES : 0;
    if (sf == 5 && quality_current) twin_release(&control, &grant);
    return result;''')
    dl = once(dl, section(dl, *si), fragment('soloarena_phy.inc') + '\n' +
              fragment('twin_release.inc') + '\n' + observer)
    for name in ('soloarena_types.inc', 'soloarena_primary.inc', 'soloarena_phy.inc', 'gain_phy.inc'):
        if dl.count(fragment(name)) != 1:
            raise ValueError('Cambio el fragmento verificado ' + name)
    return dl


def stage(args):
    """Validar rutas, alias, entradas y ambas huellas antes de escribir."""
    paths = [Path(arg).resolve() for arg in args]
    existing = [path for path in paths if path.exists()]
    if (len(paths) != 4 or len(set(paths)) != 4 or
            (paths[0].name, paths[1].name) != ('dual.c', 'dual-dl.c') or
            any(a.samefile(b) for a, b in combinations(existing, 2))):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    src, dl, dst, dst_dl = paths
    for target in (dst, dst_dl):
        if not target.parent.is_dir() or (target.exists() and not target.is_file()):
            raise ValueError('Destino no disponible para TWIN')
    app = twin(source(src, DUAL_SHA256))
    phy = downlink(source(dl, DUAL_DL_SHA256))
    app_bytes = checked(encoded(app), TWIN_SHA256, 'TWIN app_main.c')
    dl_bytes = checked(encoded(phy), TWIN_DL_SHA256, 'TWIN dl_rar.c')
    dst.write_bytes(app_bytes)
    dst_dl.write_bytes(dl_bytes)


if __name__ == '__main__':
    stage(sys.argv[1:])
