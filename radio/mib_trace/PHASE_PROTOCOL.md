# Capture phase and SIB1 continuity

Astra A, Sol B. Public broadcast counters only, no raw samples, identifiers,
operator registration or transmission. ESP32-S3. Same clock, CPU, receiver
thresholds, capture lead and parsing as DUAL. Verify RX-only symbol set.

## Discovery

Order 01010101. Mode 0: ABBA. Mode 1: BAAB. Each letter is 8 scheduled
attempts after a common MIB anchor. A is SFN modulo 8 in {0,4}, B in {2,6}.
Use the earliest compatible grid slot after the existing guard. Aim at
40 ms within an arm, 60 ms at the two changes. Preserve actual time and
skipped opportunities throughout. Compare scheduled arms with the phase
estimated from the anchored timestamp, actual grant RV, CP residual and
fine timing. A timestamp alone does not validate absolute SFN.

Primary measure: CRC and full UPER acceptance per scheduled opportunity.
16 per arm per reset, including missing acquisition and all errors.
Report counts per reset, timing and transition sensitivity separately.
Choose a candidate only with at least 5/8 strict wins, >=10 percentage
points overall advantage, no SF6 hits and validated records. Ties do
not win. Do not count capture rows as independent sessions.

## Independent confirmation

Three new resets in a fixed winning arm (2 for A, 3 for B), 96 scheduled
captures per reset. Require all three complete with 96 captures, 95
measured adjacent intervals at nominal two-step cadence, no invalid
controls or contradictions, at least one accepted message per disjoint
8-capture block, including the last, and no run of more than eight
consecutive missing messages including both edges. Report actual
timestamps separately from nominal steps. A PASS means only this horizon.
If selection fails, no post-hoc winner. Test an adaptive strategy as
a distinct exploration. Do not replace failed attempts.
