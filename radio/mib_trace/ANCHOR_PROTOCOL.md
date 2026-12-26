# Causal in-grant phase estimate on the ESP32-S3

Physical broadcast reception only. Independent series, order 23232323,
ABBA inversions 00111100, eight resets, fixed phase 0/4 or 2/6 for a
whole reset, 96 scheduled opportunities. No retries. Fixed 20 us lead.
First eight positions always unadjusted. Use the circular mean of all
trusted valid pilot angles in those eight with valid phase and RV,
regardless of CRC. For H7 times conjugate H0, a 0.5 ms baseline and
negative demodulator rotation, apply +1000 times the principal mean
angle divided by pi in Hz, rounded to nearest integer. With no usable
result use 0 Hz and keep the scheduled arm. No propagation across resets.
This measures an effective rotation in the grant, not necessarily CFO.
The phase is wrapped. A single chip cannot disambiguate physical sources.

Remaining 44 pairs follow 11 repeats of ABBA or BAAB, preset independently
from phase arm. A keeps the MIB estimate. B adds the frozen estimate
before FFT, including the assignment and both controls. Restore the
MIB value afterwards. Same correction for both positions of one pair,
unchanged soft combining rules. No second pass. No saved payloads.

Primary outcome one or more strict SIB1 messages per pair, denominator
176 scheduled pairs per arm. Select with at least five strict reset wins
out of eight and ten percentage points advantage (at least 18 extra
pairs). Require validated data, no contradictory decisions or SF6 hits.
Report all attempts including calibration and missing slots. Audit
95 intervals per reset and actual timestamps, grants, CRC, paired
and separate results, absolute angles and D0/D1. Do not call a mixed
sweep a continuity test of the corrected variant. If selected, independently
run B continuously after eight calibration positions with 96 additional
positions on each of four resets 2323. Apply SUSTAIN criteria to the 96.
Include the calibration in separate startup metrics and keep all resets.
Require lower median absolute T01 pilot angle in at least 5/8 sessions (missing arm has no vote), and no extra steps or degraded integrity, to select B.

## Implementation references

The public SI receiver stages the existing NoModem-derived sources under
$Stage. The additional receiver control uses the measured
sign convention of the local demod_full_symbol and the interval between
FFT starts of symbols 0 and 7, 7680 samples at 15.36 MS/s.

Conceptual cross-check only, no function copied. [srsRAN 4G, chest_dl.c
lines 599 to 622](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/ch_estimation/chest_dl.c#L599-L622),
AGPL-3.0-or-later, compares channel estimates between slots with the
opposite product order and negative angle. This experiment uses just
the tones in the SI assignment on ports 0/1 and takes one circular
mean over multiple completed subframes, then freezes it. Pilot mapping
reference [ETSI TS 136 211 v15.14.0 section 6.10.1.2](https://www.etsi.org/deliver/etsi_ts/136200_136299/136211/15.14.00_60/ts_136211v151400p.pdf#page=144).
