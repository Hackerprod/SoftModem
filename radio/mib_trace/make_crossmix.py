# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stage the paired public SF5 experiment with four balanced blocks per reset."""
from pathlib import Path
import sys

import make_pairsib
import make_sustain
from make_gap import once


def crossmix(source):
    """Switch arms only at complete pair boundaries in modes two and three."""
    staged = make_sustain.sustain(source)
    return once(staged,
                '    return phase_mode >= 2 ? phase_mode - 2 : phase_mode ^ (block == 1 || block == 2);',
                '''    /* The paired sweep uses four blocks of 24 slots each. */
    if (phase_mode == 2 || phase_mode == 3) {
        int group = i / 24;
        return (phase_mode - 2) ^ (group == 1 || group == 2);
    }
    return phase_mode >= 2 ? phase_mode - 2 : phase_mode ^ (block == 1 || block == 2);''')


if __name__ == '__main__':
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in sys.argv[1:])
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = crossmix(src.read_text(encoding='utf8'))
    dl_text = make_pairsib.paired_downlink(dl.read_text(encoding='utf8'))
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')
