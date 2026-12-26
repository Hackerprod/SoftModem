# Dual-core SI timing

Same passive public broadcast pipeline as sched fast mode. No changes to the 2 ms guard, MIB/rate gates, CFI hypotheses, SF6 veto, CRC, UPER or eight-call limit. Use the existing worker for CFI3, synchronously join before cleanup. Measure free stack, submissions, joins and busy fallback. Retain failed attempts and resets without SI.

Gate: 9 resets x up to 12, compare both four-bit masks freshly computed serial and parallel for the same input, rotating AB/BA. Require at least 50 singleton positives, one UPER, no SF6 hits, errors, mismatch or fallback, joins equal submits, free worker stack >=512 bytes and at least 10% time saving for the masks. Exclude this duplicated work from cadence measurements.

Then two separate series, each 9 resets x 12. Require 108/108 scheduled and captured, 99 links, no failures, controls empty, UPER present, >=95 links in 1 or 2 steps and sum of steps <=198 per series. Report measured timestamp deltas independently (mean, min, max, above 40 ms), not just nominal grid or successful captures. No slot interval across resets. Do not count predicted grid indices as valid messages.

Additional series authorized separately after shadow evaluation. If both active series achieve nominal timing on all measured sweeps, same firmware, three resets using fast wrap with 36 scheduled attempts per reset. Require 108 captured, 105 links and >=100 at one or two steps, 210 total steps maximum. No substitution. Report individual sweeps and HYP comparisons separately. Strictly a diagnostic extension, not part of the original two series.

Follow-up on 0/108 CRC during the extension. Fixed order NWWN WNNW, eight fresh resets, N normal, W wrap. Both use the identical dual binary and parallel processing. Keep earlier negative series separate. Accept at least one verified UPER with all jobs and no fallback as evidence against a permanent inability to decode in that mode, not proof of identical reception quality. No substitution. A mode with no successes remains unresolved.
