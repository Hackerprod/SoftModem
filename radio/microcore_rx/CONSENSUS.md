# Calibrating the receive clock from SF5

Follow-up to [acquisition diagnostics](ACQUISITION.md). This MicroCore profile only receives broadcast data. All trials used the original ESP32-S3, six scan rounds, one segment and an initial clock estimate of -9100 ppb. The center settings alternate between 2165000 and 2165040 kHz.

## What the trace revealed

The [six instrumented sweeps](pair_trace_logs/index.json) preserved the original selector. Replay found 73 compatible pairs out of 91. The other 18 missed the timing gate. No pairs failed on PCI or carrier frequency. Four sweeps were ambiguous because some pairs passed while others in the same group disagreed. Zero clock compensation and reversed sign both yielded zero qualifying pairs in all six offline replays.

Two sweeps reached tracking. The fixed carrier branch confirmed 12 and 5 of 12 periodic windows, respectively. The 14 weak references included four rejected timing innovations, all negative. A negative value means the observation arrived earlier than the prediction. No clock update passed the two-observation gate. A valid broadcast decode alone does not update this model.

## Recovery rule

1. Preserve direct SF0 and the original SF5 pair selector. Only a complete error-free sweep with neither result can enter recovery.
2. Require at least five SF5 observations. Reserve the final two in capture order. Estimate drift as the median of pairwise slopes over earlier observations. Round once to whole ppb and reject values outside the existing clock range.
3. Check every pair including the two reserved observations and all cross pairs. Require the same cell, carrier difference below 7 kHz and absolute corrected timing residual below 2 microseconds. There is no subset selection or second fit.
4. Use the accepted estimate for projection and tracking. The two reserved observations validate the slope, but the original selector already inspected them. Confirm the cell separately using fixed carrier ARM 0, distinct buffers, interblock coherence, valid fields, matching CRC and valid counts, and clean negative controls.

All four historical ambiguous sweeps met the timing requirements in replay. Their estimates were -8292, -8628, -8678 and -8856 ppb. They had no tracking buffers, so they cannot be counted as confirmed recoveries.

## Reproduction

Use the [joint build procedure](JOINT.md#reproduce) with `prepare_pair_trace.py` or `prepare_consensus.py`. Run `microcore.cmd run lte_joint 2165000 6 -9100 1` with a fresh UTF-8 trace. Run `python -B replay_pair_trace.py` and `python -B replay_consensus.py` in this folder for the two data sets. The trace app hash is `13E20E80E32AC56B8387CCC3F0E65F7773670EF0F9B3D39B0EE7142A8C4A4D94`.

The [first static allocation trial](consensus_logs/static/consensus-20261223035413.txt) encountered MIB workspace error -13 on all 28 branch decodes. Exclude it from performance totals. The revised firmware requests only the slopes needed in PSRAM and releases them before projection. The internal decoder arena is unchanged.

## Physical results after the memory fix

[Application](bin/consensus.bin) SHA-256 `0089D3AEB90B9040D154E00B13BD303ABCF7D4DCD9995D8E325B60E389AB2FA1`. See the [run index](consensus_logs/index.json) for event checks and trace names. Both new sweeps contained six observations from PCI 349. The original decision was ambiguous on each of the same sweeps. The revised estimate passed all 15 pair comparisons per sweep. The experiment stopped at two recovered runs. This small sample cannot establish a long-term success rate.

| Sweep | Effective ppb | Valid fixed / 48 | Confirmed / 12 | Last confirmed |
|---|---:|---:|---:|---:|
| [2165000 kHz](consensus_logs/consensus-20261223035554.txt) | -8187 | 5 | 1 | 5 s |
| [2165040 kHz](consensus_logs/consensus-20261223035706.txt) | -8875 | 27 | 8 | 40 s |

The cascade matched the fixed arm. Neither run updated the clock after acquisition. In the first, five weak samples missed the time gate. The signed error went from -4.63 us at 18 s to -20.19 us near 51 s. The second had only one weak observation (-3.565 us at 36.58 s). The timing trend is consistent with clock drift but does not isolate the cause of packet loss. The later measurements were periodic, not continuous. Neither run confirmed the last window. All nine Monogoto interval checks returned no events as expected for passive reception.

The next experiment should test clock reacquisition on independent observations when the initial estimate goes stale. Keep the current gate as a control and compare broadcast confirmations from the same buffers before adopting any change.

See [dynamic clock recovery](RECOVERY.md) for the subsequent board tests.
