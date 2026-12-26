# SIB1 phase crossover on ESP32-S3

[Protocol](PHASE_PROTOCOL.md) | [Aggregate rows](phase.json) |
[Collector](phase_host.py) | [Timing analysis](phase_metrics.py)

Sol D confirmed the eight sessions and hashes. No preferred arm met the
predeclared thresholds. No replacement of attempts.

| Run | A / 16 | B / 16 |
|---:|---:|---:|
|1|1|1|
|2|0|0|
|3|0|0|
|4|0|0|
|5|5|3|
|6|1|0|
|7|0|0|
|8|0|0|

All 256 captures completed. A 7/128 with 117 assignments, B 4/128 with
100. Two wins and six ties for A, +2.34 percentage points. The 217
assignments gave 11 accepted payloads, all passing CRC and UPER. No SF6
control hits. There were 232 same-arm intervals and 16 planned switches.
One of eight first attempts, one of sixteen after switching and nine of
232 interiors decoded. Inferred phases 0/2/4/6 each had 64 planned slots,
55/49/62/51 assignments, actual RV 0/2/3/1 and 3/2/4/2 valid messages.
The MIB and capture times share the receiver clock. The data do not
establish an independent absolute SFN or a causal advantage.

The nominal 20 us lead was 19.496 to 19.633 us in receiver timestamps.
Reconstructed CP positions ranged from 263 to 313 at 15.36 MS/s.
No clipping at the subframe edges was indicated by that range.
