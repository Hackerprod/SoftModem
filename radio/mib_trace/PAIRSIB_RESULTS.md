# Combining two observations on the ESP32-S3

[Plan](PAIRSIB_PROTOCOL.md) / [Counters](pairsib.json) /
[Validator](pairsib_host.py)

| Reset | Control windows /24 | Assigned to combining /24 | Longest run without strict message | Blocks covered /12 |
|---|---:|---:|---:|---:|
|1|0|2|68|2|
|2|7|16|8|12|
|3|0|0|96|0|
|4|0|0|96|0|
|5|7|17|10|12|
|6|0|0|96|0|
|7|0|0|96|0|
|8|0|0|not acquired for SI|0|

There were 672/768 physical captures and 665/760 possible within-run
intervals. Reset 8 confirmed PBCH but did not start the SI loop. No
observed SF6 veto. 52 messages passed the strict checks. Combining was
actually invoked 124 times and accepted 28 times. This does not prove that
the second component would have failed alone. The two arms use different
opportunities, assigned before knowing their outcome.

Sol D confirmed 14/192 vs 35/192 scheduled windows with any valid message.
The difference of 10.94 percentage points exceeds 10, but only 3 of 8
resets were wins. No promotion. Only reset 2 met fixed-block coverage and
the run-length limit, and even that reset had eight consecutive misses.
No session covered all sliding eight-slot windows.
