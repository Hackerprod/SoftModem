# Continuous pairing, exploratory only

Independent new passive broadcast test. No comparison or promotion.
Use the fixed 20 us lead, prior pairing rules always enabled, unchanged
CRC and UPER. Order 2323 (0/4, 2/6, 0/4, 2/6), no replacement.
Four resets x 96 scheduled slots, 48 fixed pairs per reset.
Require all four resets to have 96 captures, 95 measured positive
two-step intervals at nominal 40 ms, all 12 disjoint eight-slot blocks
covered, no run of missed strict messages longer than eight including
edges, no SF6 or conflicting assignments and all prior validation checks.
Report observed intervals, actual sums, strict messages, pair coverage,
and the 89 sliding eight-slot windows separately for each reset.
Missing slots count as failures. No payload storage or reused successes.
Order uses inverse flags 0000. Prior PAIRSIB won 3/8 vs 5/8 required. Phase is confounded with reset and time. Separate integrity and continuity.
