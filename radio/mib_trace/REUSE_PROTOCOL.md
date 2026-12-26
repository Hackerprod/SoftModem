# REUSE: preserving symbol 1 for pilots and control

Astra A and Sol B. Passive public broadcast reception only. Baseline
PROBE with SMOOTH, without REPLICA. The latter is a separate diagnostic.
Each batch_mask for SF5 or the separate SF6 control has its own scratch,
inputs, CFO, and four-port channel estimates. Keep the 600 used bins of
the symbol 1 FFT that was already required to form H2 and H3. Copy the
two halves from NFFT-NUSED/2 and 1 before reusing the FFT buffer for
symbol 0. The zero bin is absent. Preserve channel estimates, LLR order,
normalize=false, decision rules, negative control, fallback and worker
synchronization. Never share a compact grid across masks or captures.
Use 16-byte aligned arena allocations with bounds checks, clear ref/buf
before rewind and release all transient data. Runtime CFI count and REG
mapping remain authoritative. Worst observed geometry must fit in 27 KiB.

Shadow image reusecheck, two physical resets order 23 with inversion 00.
Run the original second FFT and original LLR on symbol 1. Compare all 600
complex bins bit for bit and all 8 LLRs of every participating symbol 1
REG with the compact result. Only the original is used to decide.
Both sessions must have 96 positions, measurements and 96 inspections for
each SF. No skipped comparisons, errors, differing bins or LLRs, fallback
or control anomalies. Require both CFI 2 and 3 ranges to be nonempty.
Timing is reported separately here because the shadow deliberately
repeats work. No substitution. No activation until this check passes.

REUSE active is a new series with 8 resets 23232323 inversion 00111100,
two distinct projected halves as PROBE, eight calibration slots and
44 balanced pairs. Retain all PROBE integrity controls and SMOOTH criteria
including at least 18 extra pairs per planned 176, 5/8 strict session
wins, 5/8 simultaneous paired D0 D1 T01 improvements, 760/760 positive
two-step intervals. No retest or pooling. Report SF0 evidence separately.
If selected, independent REUSEHOLD, four resets 2323 inversion 0000,
104 positions including eight calibration, measuring both equalizations.
B drives all 96 postcalibration observations of each reset. All HOLD
requirements apply. Require same controls and complete compact coverage.
No within-series timing saving estimate against unrelated captures.

RUSE lines before GRID, ordered SF5 and SF6, integer fields:
sf shadow calls active fail bins diff want2 want3 used2 used3 llr bad.
calls counts all batch_mask entries for the SF, active counts invocations
fully using the compact operation (shadow comparison or active path).
fail counts internal instrumentation anomalies. bins counts the number
of complex bins compared, diff counts nonidentical complex bins.
want2 and want3 are expected symbol 1 REG counts derived independently
from runtime nregs and mappings. used2/3 are actual compact symbol 1 REG
counts. llr counts floats compared, bad counts differing floats.
Shadow requires bins=600*calls and llr=8*(used2+used3). Active has no
reference calculation and requires bins=diff=llr=bad=0. For either mode
active=calls=SI attempts, fail=0, with expected and actual counts equal.
Provide both lines even if no SI was possible. No payload or signal logs.
