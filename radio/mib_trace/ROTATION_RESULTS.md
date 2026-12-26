# Phase change inside a received subframe

[Protocol](ROTATION_PROTOCOL.md) / [Data](rotation.json) / [Analysis](rotation_metrics.py)

Same buffer and unique assignment, same CRC and UPER. Angles are principal
values measured between reference symbols 0 and 7. These are not absolute
frequency errors. Coherence in thousandths. Each reset scheduled 32 slots.

|Reset|Captured|Matched|Control|Rotated|Median mrad|Median coherence|
|---:|---:|---:|---:|---:|---:|---:|
|1|0|0|0|0|-|-|
|2|32|25|0|1|2355|294|
|3|32|28|1|1|454|289.5|
|4|32|32|0|4|-437.5|248|
|5|32|30|7|8|509.5|318.5|
|6|32|31|12|11|67|279|
|7|32|26|10|4|391.5|205|
|8|32|32|7|0|780|284.5|

PBCH confirmed in all eight resets (8/8/8/8/8/8/4/6). First reset missed both 40 MS/s
checks. Control 37/256, corrected 29/256. Among 204 matching assignments
19 common successes agreed byte for byte, 18 control-only, 10 corrected-only,
157 neither. No SF6 or RV mismatches. Three wins, three losses, two ties.
Reject selection. The union is a retrospective count, not measured
performance at 40 ms. Of 217 observed intervals, 19 were two steps,
14 three steps, 184 four steps. Phase switching and duplicated work
affect the schedule and change the redundancy version distribution.
Descriptively, below 500 mrad absolute both had 22/104, between 500 and
999 mrad control had 15/71 vs 6/71. Strong session confounding prevents
using these bins as a correction rule.

