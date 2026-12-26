# SPDX-License-Identifier: AGPL-3.0-or-later
"""Add deferred capture timing to a staged dual receiver without changing RF."""
from pathlib import Path
import sys

from make_gap import once


STORAGE = r"""
/* Store only timing and completion flags during the capture series. */
enum { MARGIN_CAPACITY = 36 };
static struct capture_margin {
    int64_t dispatch, at, step, returned, timestamp, fixed;
    bool ok, work;
} *margin_rows;
static int margin_count;
"""

ALLOCATE = r"""    /* Allocate once after the receiver and fixture checks are complete. */
    margin_rows = heap_caps_calloc(MARGIN_CAPACITY, sizeof *margin_rows,
                                   MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    if (!margin_rows) {
        puts("ERR init=-78");
        fflush(stdout);
        vTaskDelete(NULL);
        return;
    }
"""

REPORT = r"""    /* Defer differences and serial output until all capture deadlines pass. */
    for (int i=0; i<margin_count; ++i) {
        const struct capture_margin *cur=&margin_rows[i];
        const struct capture_margin *prev=i ? cur-1 : NULL;
        bool pair=prev && prev->ok && cur->ok;
        printf("SLACK i=%d ok=%d work=%d step=%d rx=%lld proc=%lld gap=%lld dt=%lld slack=%lld fixed=%lld\n",
            i,cur->ok,cur->work,prev ? (int)(cur->step-prev->step) : 0,
            (long long)(cur->ok ? cur->returned-cur->timestamp : 0),
            (long long)(prev ? cur->dispatch-prev->returned : 0),
            (long long)(pair ? cur->timestamp-cur->dispatch : 0),
            (long long)(pair ? cur->timestamp-prev->timestamp : 0),
            (long long)(prev ? cur->at-2*(int64_t)ms-cur->dispatch : 0),
            (long long)cur->fixed);
    }
    discard(margin_rows, MARGIN_CAPACITY * sizeof *margin_rows);
    margin_count=0;
"""


def app(source):
    """Fail before writing if the staged loop or any measurement anchor changed."""
    loop = '    for (int i = 0; i < (directed ? 36 : 12); i++) {'
    source = once(source, loop, loop + '''
        struct capture_margin *row=&margin_rows[i];''')
    decl = 'static unsigned ready40;'
    source = once(source, decl, decl + STORAGE)
    snapshot = '    after_init = heap_snapshot_now();'
    source = once(source, snapshot, ALLOCATE + snapshot)
    ready = '            ready40+=margin>=0;'
    source = once(source, ready, ready + '''
            row->fixed=margin;''')
    call = 'capture(s, at - 20 * us, false, &b, &t)'
    source = once(source, f'        if (!{call}) continue;', f'''        bool captured={call};
        int64_t returned=(int64_t)sdr_cycles64();
        /* Preserve the return mark even when the receiver supplied no timestamp. */
        row->returned=returned;
        row->dispatch=(int64_t)dispatch;
        row->at=(int64_t)at;
        row->step=(int64_t)step;
        row->ok=captured;
        margin_count=i+1;
        if (!captured) continue;
        row->timestamp=(int64_t)t;''')
    end = '        work_cycles+=sdr_cycles32()-begin_work;'
    source = once(source, end, end + '''
        row->work=true;''')
    grid = '    printf("GRID links='
    return once(source, grid, REPORT + grid)


if __name__ == '__main__':
    src, dst = (Path(arg).resolve() for arg in sys.argv[1:])
    if src.name != 'dual.c' or dst.name != 'app_main.c' or src == dst:
        raise ValueError('Expected dual.c and staged app_main.c')
    dst.write_text(app(src.read_text(encoding='utf8')), encoding='utf8')
