# SIB1 matched redundancy windows

Exploratory new stage proposed by Astra A and reviewed by Sol B.
Use the original 20 us lead. No change to CP search or on-air behavior.
Only public SIB1 decoded, no stored samples or subscriber data.
Eight new resets 23232323 with pattern inversion 00111100. Within an
anchor, start on SFN modulo 8 of 0 or 2, then take two observations per
80 ms system-information window. Assign pairs in repeating order
independent / combine / combine / independent (swap for inversion).
48 scheduled windows per reset, 24 per strategy. No replacement.

Only combine compatible real observations in one anchored window after
rate recovery and before turbo decoding. No cached successful messages.
Clear temporary soft data between windows. Require consistent RV and phase,
timing, K, matching unique assignment and negative control empty. Reject
an invalid second observation from the strict results. Keep raw CRC and
UPER separate from the strict count. No extra turbo pass. A combined
success is one accepted window, not proof both components failed.

Compare windows containing at least one strict acceptance, per session
and overall. Advance to a sustained run only if combined wins >=5/8,
improvement >=10 percentage points, no SF6 positives, no broken invariants
or missed internal deadlines. For stability use the previous full-run
criterion of every 8 slots covered, no consecutive misses over 8, including
edges, 96 captures and 95 two-step intervals in each independent session.
Reject credit for missing attempts. No time interpolation across resets.
