# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stage a balanced timing experiment for the two fixed phase modes."""
from pathlib import Path
import sys

from make_gap import once
from make_phase import app, downlink


def fine(source):
    """Keep the phase grid and diagnostics unchanged and vary only the lead."""
    source = once(app(source), 'static int phase_count, phase_mode = -1;', '''
static int phase_count, phase_mode = -1, fine_inverse;

/* Complement the balanced pattern on inverse runs only. */
static int fine_lead(int i)
{
    static const int early[] = {0, 1, 1, 0, 1, 0, 0, 1};
    if (phase_mode != 2 && phase_mode != 3) return 20;
    return (early[i % PHASE_BLOCK] ^ fine_inverse) ? 20 : 8;
}''')
    source = once(source, '    phase_mode = -1;', '''    phase_mode = -1;
    fine_inverse = !strncmp(line, "inv ", 4);
    if (fine_inverse) {
        line += 4;
        if (strncmp(line, "phase2 ", 7) && strncmp(line, "phase3 ", 7)) {
            puts("ERR command");
            return;
        }
    }''')
    return once(source, 'capture(s, at - 20 * us, false, &b, &t)',
                'capture(s, at - fine_lead(i) * us, false, &b, &t)')


if __name__ == '__main__':
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in sys.argv[1:])
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = fine(src.read_text(encoding='utf8'))
    dl_text = downlink(dl.read_text(encoding='utf8'))
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')
