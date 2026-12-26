# SPDX-License-Identifier: AGPL-3.0-or-later
"""Instrumenta los dos sondeos originales de SMOOTH antes de leer el MIB."""
from pathlib import Path
import sys

from make_gap import once
from make_smooth import smooth, stage


# Exigir el cuerpo original completo evita ocultar cambios en la puerta de entrada.
ORIGINAL = """/* A second sampling rate moves images away. Report the result independently of PBCH. */
static void real_cell(struct stats *s, const struct group *g, float cfo)
{
    for (int k = 0; k < 2; k++) {
        uint64_t at = projected_at(g->origin + 104000U - 150 * us, 5 * ms, s->ppb, 0, NULL), t;
        struct esp_sdr_rx_burst b;
        /* Scheduled ages include missed opportunities. Counts report actual captures. */
        unsigned age = (unsigned)((at - g->origin) / ms);
        if (k == 0) s->age_ms = age;
        else s->probe2_ms = age;
        if (!capture(s, at, true, &b, &t)) continue;
        s->probes++;
        int n = cs_decimate_by(b.words, burst_n, 40, 0, g_x0);
        float peak = cs_pss_peak(g_x0, n, g->pci % 3, cfo);
        if (peak >= 0.25f) s->passes++;
    }
}

"""


def instrument(staged):
    """Sustituye solo real_cell y su llamada. El PHY y el informe previo quedan intactos."""
    helpers = Path(__file__).with_name('probe_diag.inc').read_text(encoding='ascii')
    staged = once(staged, ORIGINAL, '')
    marker = '/* Only diagnostics leave RAM. One history per branch prevents cross confirmation. */'
    staged = once(staged, marker, helpers + '\n\n' + marker)
    return once(staged, '''            real_cell(s, g, cfo);
            read_mib(s, g, khz, cfo, first_arm);''', '''            struct probe_run run = {0};
            real_cell(s, g, cfo, join_inverse ^ (phase_mode == 3), &run);
            read_mib(s, g, khz, cfo, first_arm);
            probe_report(&run);
            discard(&run, sizeof(run));''')


def probe(source):
    """Mantiene el cruce completo de SMOOTH y sus ocho posiciones de calibracion."""
    return instrument(smooth(source))


if __name__ == '__main__':
    stage(probe, sys.argv[1:])
