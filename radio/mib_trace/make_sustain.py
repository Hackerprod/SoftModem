# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stage the paired public SF5 experiment with all pairs enabled."""
from pathlib import Path
import sys

import make_pairsib
from make_gap import once


def sustain(source):
    """Change only the assignment and retain all pairing and acceptance checks."""
    staged = make_pairsib.pairsib(source)
    staged = once(staged, '            static const int pattern[] = {0, 1, 1, 0};\n', '')
    return once(staged, '.mix = pattern[(i / 2) % 4] ^ join_inverse', '.mix = 1')


if __name__ == '__main__':
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in sys.argv[1:])
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = sustain(src.read_text(encoding='utf8'))
    dl_text = make_pairsib.paired_downlink(dl.read_text(encoding='utf8'))
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')
