# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stage phase diagnostics and compare public broadcast decodes in memory."""
from pathlib import Path
import sys

from make_gap import once
import make_phase


# Extend the existing post-fixture allocation. Keep no payload in the rows.
FIELDS = r"""    int16_t angle, coh;
    uint8_t ready, err, rot_crc, rot_uper, trust, same;
} *phase_rows;
extern int rot_mode, rot_ready, rot_angle, rot_coh, rot_len;
extern uint8_t rot_payload[128];"""

COMPARE = r"""    /* Only the paired arm has two independent parser results to compare. */
    if (phase_count) {
        struct phase_row *row = &phase_rows[phase_count-1];
        row->ready = rot_ready != 0;
        row->angle = rot_angle;
        row->coh = rot_coh;
        row->err = rc || len < 0 || rot_len < 0 || ((a | b) & 8U) ||
                   rot_len > (int)sizeof(rot_payload) || len > (int)sizeof(payload);
        row->rot_crc = rot_len > 0;
        row->rot_uper = rot_mode ? raw_valid : probe_parse(rot_payload, rot_len) == 0;
        row->trust = g != 0 && (unsigned)g == choice && !b && !row->err;
        row->same = !rot_mode && raw_valid && row->rot_uper && len == rot_len &&
                    !memcmp(payload, rot_payload, (size_t)len);
    }
    discard(rot_payload, sizeof(rot_payload));
    discard(&info,sizeof(info));"""

REPORT = r"""
        printf("ROT i=%d ready=%d angle=%d coh=%d err=%d crc=%d uper=%d trust=%d same=%d\n",
               i,r->ready,r->angle,r->coh,r->err,r->rot_crc,r->rot_uper,r->trust,r->same);"""


def app(source):
    """Preserve phase scheduling and use the original full parse in single mode."""
    source = make_phase.app(source)
    source = once(source, '} *phase_rows;', FIELDS)
    anchor = '        uint32_t begin_work=sdr_cycles32();'
    source = once(source, anchor, '''        /* Exclude ordinary diagnostics from the paired experiment. */
        rot_mode = row ? (phase_mode >= 2) : -1;
        uint32_t begin_work=sdr_cycles32();''')
    anchor = '        inspect_capture(s,b.words,cp,fallback_cfo);'
    source = once(source, anchor, anchor + '\n        rot_mode = -1;')
    anchor = '    if (!rc && !fixture_check()) {'
    source = once(source, anchor, '    rot_mode = -1;\n' + anchor)
    anchor = '    if (len<0) s->si_errors++;'
    source = once(source, anchor, '    bool raw_valid = false;\n' + anchor)
    anchor = '        gap_parsed(status_counts[0] > before);'
    source = once(source, anchor, '''        raw_valid = status_counts[0] > before;
        gap_parsed(raw_valid);''')
    source = once(source, '    discard(&info,sizeof(info));', COMPARE)
    anchor = 'r->veto,(long long)r->dt);'
    return once(source, anchor, anchor + REPORT)


if __name__ == '__main__':
    import rotation_phy

    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in sys.argv[1:])
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = app(src.read_text(encoding='utf8'))
    dl_text = rotation_phy.transform(make_phase.downlink(dl.read_text(encoding='utf8')))
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')
