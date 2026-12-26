# SPDX-License-Identifier: AGPL-3.0-or-later
"""Instrument GAP8 in memory for the public SI SF5 monitor only."""

from make_gap import once


_COUNTERS = r"""
static struct {
    unsigned long long cycles, saved, overhead;
    unsigned calls, skip, cut4, cut6, stopped, crc, uper, unsupported;
    unsigned hist[3][3];
    bool pending_loss;
} cost_session;

/* Compare the full packed block including CRC. K is byte aligned here. */
static unsigned cost_band(const uint8_t *previous, const uint8_t *out, int bytes)
{
    unsigned distance = 0;
    for (int i = 0; i < bytes; i++)
        distance += __builtin_popcount((unsigned)(previous[i] ^ out[i]));
    return distance >= (unsigned)bytes ? 2 : distance != 0;
}

/* Volatile stores keep the erase even when the stack frame goes away. */
static void cost_clear(volatile uint8_t *previous, int bytes)
{
    for (int i = 0; i < bytes; i++) previous[i] = 0;
}
"""

_REPORT = r"""
    printf("COST mode=%d active=%d cycles=%llu calls=%u saved=%llu skip=%u overhead=%llu",
           mode, COST_ACTIVE, cost_session.cycles, cost_session.calls,
           cost_session.saved, cost_session.skip, cost_session.overhead);
    printf(" cut4=%u cut6=%u stopped=%u crc=%u uper=%u",
           cost_session.cut4, cost_session.cut6, cost_session.stopped,
           cost_session.crc, cost_session.uper);
    for (int i = 0; i < 3; i++)
        printf(" z%d=%u l%d=%u h%d=%u", 24 + 22*i, cost_session.hist[i][0],
               24 + 22*i, cost_session.hist[i][1], 24 + 22*i, cost_session.hist[i][2]);
    printf(" unsupported=%u\n", cost_session.unsupported);
    memset(&cost_session, 0, sizeof(cost_session));"""

_INIT = r"""    /* Include setup once, even if the decoder rejects the block. */
    uint32_t start = gap ? sdr_cycles32() : 0;
    int error = 0;
    if (srsran_tdec_init(decoder, K)) error = -ENOMEM;
    else if (srsran_tdec_new_cb(decoder, K)) error = -EINVAL;
    if (error) {
        if (gap) cost_session.cycles += (uint32_t)(sdr_cycles32() - start);
        return error;
    }"""

_SETUP = r"""    if (gap) cost_session.cycles += (uint32_t)(sdr_cycles32() - start);
    uint8_t previous[128];
    const int bytes = K / 8;
    const bool eligible = gap && K > 0 && K % 8 == 0 && bytes <= (int)sizeof(previous);
    if (gap && !eligible) cost_session.unsupported++;
    unsigned bands[3] = {0};
    bool cut = false;
"""

_DECISION = r"""        bool valid = zero < payload_bytes && ones < payload_bytes &&
                     srsran_crc_checksum_byte(&crc, out, K) == 0;
        const int call = iteration + 1;
        if (gap) {
            /* Only decoder and original validation work enter the denominator. */
            uint32_t elapsed = sdr_cycles32() - start;
            cost_session.cycles += elapsed;
            cost_session.calls++;
            if (cut) {
                cost_session.saved += elapsed;
                cost_session.skip++;
            }
            if (zero == payload_bytes || ones == payload_bytes) gap_session.uniform++;
        }
        if (valid) {
            if (gap) {
                gap->accepted = call;
                if (cut) {
                    cost_session.crc++;
                    cost_session.pending_loss = true;
                }
            }
            *crc_ok = 1;
            break;
        }
        if (!eligible || call % 2) continue;

        /* Only the first high distance at four or six can trigger a stop. */
        if (!cut && call <= 6) {
            start = sdr_cycles32();
            if (call >= 4) {
                unsigned band = cost_band(previous, out, bytes);
                bands[call / 2 - 2] = band;
                cut = band == 2;
            }
            if (!cut && call < 6) memcpy(previous, out, bytes);
            cost_session.overhead += (uint32_t)(sdr_cycles32() - start);
            if (cut) {
                if (call == 4) cost_session.cut4++;
                else cost_session.cut6++;
                if (COST_ACTIVE) {
                    gap->stopped = true;
                    break;
                }
            }
        } else {
            /* Comparisons after a decision are diagnostic only. */
            bands[call / 2 - 2] = cost_band(previous, out, bytes);
        }
        if (call < 8 && (cut || call == 6)) memcpy(previous, out, bytes);
        if (call == 8)
            for (int i = 0; i < 3; i++) cost_session.hist[i][bands[i]]++;
    }
    /* Charge one erase whenever the second call failed, including early exits. */
    if (eligible && (!gap->accepted || gap->accepted > 2)) {
        start = sdr_cycles32();
        cost_clear(previous, bytes);
        cost_session.overhead += (uint32_t)(sdr_cycles32() - start);
    }
"""


def transform(source, active=False):
    """Fail on mismatched anchors and keep shadow mode as the default."""
    if type(active) is not bool:
        raise TypeError("active must be boolean")
    anchor = "    bool turbo;\n};"
    source = once(source, anchor, "    bool turbo, stopped;\n};\n"
                  f"enum {{ COST_ACTIVE = {int(active)} }};\n" + _COUNTERS)
    anchor = "    if (iteration && valid) gap_session.parsed[iteration > 4]++;"
    source = once(source, anchor, anchor + """
    if (iteration && valid && cost_session.pending_loss) cost_session.uper++;
    cost_session.pending_loss = false;""")
    anchor = "if (sf == 5) gap_session.pending_iteration = 0;"
    source = once(source, anchor, """if (sf == 5) {
        gap_session.pending_iteration = 0;
        cost_session.pending_loss = false;
    }""")
    anchor = "    gap_session.pending_iteration = block->accepted;"
    source = once(source, anchor, anchor + """
    if (block->stopped) {
        cost_session.stopped++;
        return;
    }""")
    anchor = "    memset(&gap_session, 0, sizeof(gap_session));"
    source = once(source, anchor, anchor + _REPORT)
    source = once(source, "\tif (srsran_tdec_init(decoder, K)) return -ENOMEM;\n"
                  "\tif (srsran_tdec_new_cb(decoder, K)) return -EINVAL;", _INIT)
    anchor = "    const int limit = gap ? 8 : 4;"
    source = once(source, anchor, _SETUP + anchor)
    anchor = "\t\tsrsran_tdec_iteration(decoder, llr, out);"
    source = once(source, anchor, "        if (gap) start = sdr_cycles32();\n" + anchor)
    return once(source, """\t\tif (gap && (zero == payload_bytes || ones == payload_bytes))
            gap_session.uniform++;
        if (zero < payload_bytes && ones < payload_bytes && srsran_crc_checksum_byte(&crc, out, K) == 0) {
\t\t\tif (gap) gap->accepted = iteration + 1;
            *crc_ok = 1;
\t\t\tbreak;
\t\t}
\t}
""", _DECISION)
