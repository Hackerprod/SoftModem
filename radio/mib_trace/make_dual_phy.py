# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stage optional parallel CFI decoding for the public SF5 and SF6 monitor."""
from make_gap import once


WORKER = r"""
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

/* The monitor owns the counters and reads worker results only after join. */
int dual_on;
unsigned dual_submit, dual_join, dual_busy, dual_stack;

struct dual_phy_job {
    float *soft;
    int nregs, sf, result;
    unsigned stack_bytes;
};

static void dual_phy_decode(void *arg)
{
    struct dual_phy_job *job = arg;
    job->result = batch_decode(job->soft, job->nregs, job->sf);
    /* ESP IDF reports unused stack in bytes. */
    job->stack_bytes = uxTaskGetStackHighWaterMark(NULL);
}

"""

SERIAL = """    for (int j = 0; j < 3; j++) {
        int ret = batch_decode(soft[j], counts[j], sf);"""

PARALLEL = """    /* All validation and possible fallback exits precede submission. */
    struct dual_phy_job job;
    bool submitted = false;
    if (dual_on == 1) {
        /* Initialize the shared lazy tables before either decoder runs. */
        srsran_sequence_state_t warm;
        srsran_sequence_state_init(&warm, sf * 512U + PCI);
        batch_erase(&warm, sizeof(warm));
        job = (struct dual_phy_job){ .soft = soft[2], .nregs = counts[2], .sf = sf };
        submitted = sdr_phy_worker_submit_if_idle(dual_phy_decode, &job);
        if (submitted) dual_submit++;
        else dual_busy++;
    }
    for (int j = 0; j < 3; j++) {
        int ret;
        if (submitted && j == 2) {
            /* The worker already descrambled this buffer in place. */
            sdr_phy_worker_join();
            if (!dual_join || job.stack_bytes < dual_stack) dual_stack = job.stack_bytes;
            dual_join++;
            ret = job.result;
        } else {
            ret = batch_decode(soft[j], counts[j], sf);
        }"""


def transform(source):
    """Reject drift and restrict the edit to the staged public batch path."""
    anchor = "unsigned batch_mask(const uint32_t *words, int n, int start, float cfo, int sf, unsigned *fallback);"
    source = once(source, anchor, WORKER + anchor)
    start = source.index(anchor)
    end = source.index("\noriginal:", start)
    block = source[start:end]
    if "(sf != 5 && sf != 6)" not in block or "!common_dl_rnti(0xffff)" not in block:
        raise ValueError("Missing public SI guards")
    return source[:start] + once(block, SERIAL, PARALLEL) + source[end:]
