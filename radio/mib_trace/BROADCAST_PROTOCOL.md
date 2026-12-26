# Passive broadcast continuation

Primary series fixed before collection. Four restarts at the same tune and AB order as dcprobe, six acquisition rounds, no replacement of failures. Each session allows up to 24 pairs of MIB slots. Stop the search on the first eligible current confirmation from dynamic arm B, bit 8 (instantaneous PSS frequency and PBCH mean removal). Require a positive independent rate probe, coherent frame progression, supported 50 PRB/4 port configuration and valid REG configuration for SI. Use at most twelve even-frame SF5 opportunities per acquired session. Count all exclusions and failures separately. No new acceptance thresholds.

Keep CFI with CRS and PSS alignment distinct, require the existing wrong-subframe veto. Report diagnostic correlator high scores separately from strict votes. Treat a grant for SI-RNTI, a transport CRC and the initial SIB1 parser as different outcomes. No complete ASN.1 decoder is claimed. The SI decoder chooses its own control hypothesis. No raw samples, payloads, cell identifiers, subscribers, credentials, transmission or registration. Test only software RX images after verifying the board image and ELF. Keep follow-ups separate from the primary run.

## Additional paired series

Four new resets on the same plan. Before each SI call, including retry, use the original four-port vote and SF6 veto at that exact start and frequency. Restore CFO. PDCCH resets its own work arena. This incurs extra time and can move later captures to different even frames. Separate classifications per call at all, grant, transport CRC and partial parse stages. Compare parsed bytes against the first parse in each session in volatile memory only. The first parse has no comparator. These diagnostic votes are separate from the original timing-gated CRS/PSS votes.

## Fixed windows

Four independent restarts with 36 SF5 opportunities per admitted session. Use primary calls only, preserving indices even across losses. Nested windows of 4 and 12 average the same 32 equalized values before applying the existing SF5 decision and SF6 veto, without selection by grant or CRC. Report incomplete windows, non-finite inputs, outcomes, and score sums separately. An aggregate result does not establish the CFI in an individual subframe. The two window sizes share observations.

The first window image failed initialization (-12) before acquisition. Retain that result separately. Repeat the entire four-reset plan as broadcast_windows_sum with bounded running sums and the same order of float additions, slot boundaries and gates.

## CFO contrast and window replication

Nine restarts with at most twelve opportunities per admitted session. Fixed 4 and 12 windows on the primary path. Compare only the initial SI call per capture with a second call at its exact start using the confirmed MIB frequency. Count missing and identical frequencies without redundant computation. Report the paired outcomes among differing frequencies. Do not include retries in this contrast. Retain normal baseline retries separately. Compare bytes against each branch's first partial parse in volatile memory only.

## Timing contrast

Nine restarts, twelve scheduled attempts per admitted run. Compare both original and CP starts on each capture using the same confirmed MIB CFO. Alternate branch order by scheduled ordinal. Keep equal starts as duplicate controls. Both branches get independent integration windows and within-session parse comparisons. GRID owns these results, legacy SI transport counters are inactive in this series.

## Reversed order and content check

Nine more restarts, same grid sampling with parity reversed by original slot. Compare transport lengths, exact bytes and parsed fields on CP against its first observation and across the two branches of the same capture. Keep the first distinct CP content as a second reference and count later repetitions only. Wipe every reference locally. Extra comparison work can affect processing time.
