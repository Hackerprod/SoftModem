# Early stopping and transport diagnosis

Two consecutive shadow runs, nine resets each, up to 12 regular SF5 opportunities per reset. Keep all attempts. Same public SI path and gates as gap8. Record only aggregate counts and durations. No private data, transmission, SIM, authentication or changes to MicroCore. Prior 149 exhausted blocks are not replayable.

After failed calls 4 and 6, compare the full K-bit decision to the previous even call. Classify zero, low, high (8*d >= K). First high triggers a virtual stop; do not stop the control. Record all three distances for exhausted blocks including d68. Count any later valid CRC and UPER individually against the first stop. Net projected saving = cycles in avoided decoder calls minus rule overhead up to first stop, divided by turbo cycles including initialization. Exclude diagnostic work from modeled costs. Separately measure actual SI call, auxiliary masks and skipped grid steps between consecutive scheduled opportunities; no inference about unscheduled time before first or after last.

For active trial require >=10 percent modeled net turbo savings per series, no later valid block lost, rescues in >=2 resets per series, consistent accounting. Only then run a separate nine-reset active series. Do not assume channel equivalence or deploy a new default. Compare against six-call cap descriptively without changing acceptance criteria.

## Shared FFT and CRS comparison

Two fresh series 9 x 12. No early stops. Alternate original and batched checks AB/BA per actual attempt. Compare all four bits of both SF5 and SF6 masks and total cycles of the pair including cleanup. Keep identical SI decisions. Require >=50 singleton SF5 with empty SF6 per series, no mismatches, errors, fallback or positive controls, >=10% cycle saving per series. If both pass, run nine resets with just the shared calculation. Its grid gaps cannot be paired with a different run.
