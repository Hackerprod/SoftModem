# Processing time on ESP32-S3

Astra A / Sol B. Keep DUAL unchanged apart from timing instrumentation.
Three normal resets, 12 scheduled captures each. Report all missing
acquisitions and failed captures. Do not join across resets. RF receive only.
Keep only cycle differences and completion flags with aggregate counters.
No subscriber profile. No samples. No transmit or network access.

For each adjacent successful pair require chronological order and the
identity rx(previous) + proc + gap = dt. rx starts at the receiver timestamp
and ends on return from capture, proc runs from that return to next dispatch
and gap continues through planning, sleep and setup to the next timestamp.
Only completed work counts as a full workload. At most 33 intervals.
Compare measured timestamps with 40 ms independently of nominal grid steps.
Slack uses the chosen slot minus 2 ms at dispatch. Fixed uses the second
grid step from the prior slot regardless of actual selected slot. Neither
is a direct measurement of idle CPU. No claim of uplink feasibility.

If acquisition fails for every run, retain the result, review board
diagnostics and separate attempts from any later repeat.

Amendment before repeat: margin.bin returned ERR init=-42 in all three
attempts at pss_init. Keep margin.json unchanged. The allocation moved
from static storage to a one-time internal allocation after fixture_check.
Repeat the same three normal resets with margin2.bin. Reject an allocation
failure and check observed heap and receiver diagnostics on each reset.
