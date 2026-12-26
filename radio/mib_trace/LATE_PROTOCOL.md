# LATE · Pilot freshness and post-equalization quality on the ESP32-S3

Experimental test, independent of the failed REUSE promotion. Physical
public LTE synchronization and SI reception only. Never store samples,
identities, locations or payloads. No operator authentication or RF
transmission. The internal startup fixture is excluded from evidence.
Keep all REUSE, PROBE, TRACKED, SI gates, vetoes and compact coverage
checks. No replacement, extension, pooling or calibration on decode success.

## Frozen schedule

Eight resets, 23232323 and inversion 00111100, 96 scheduled slots per
reset. The first eight retain the original unfiltered decisions and
raw angle for TRACKED. For the remaining 44 pairs use ABBA or BAAB as
in REUSE, inverted per reset. A is now SMOOTH only. B starts from the
same SMOOTH and refreshes channel estimates. The fitting parity is the
zero-based ordinal of the scheduled pair modulo two, irrespective of
CRC, label, or previous observations. Each arm gets 11 pairs per
parity per reset. Preserve the turn of every missed observation.
Both estimators measure the exact same post-FFT grids. Only the assigned
one enters demapping and contributes to decoding. Preserve raw QUAL,
raw angle tracking, early SMT and their original units. SMT.b is one
after calibration and SMT.applied then reflects a grant in either arm.
SMT.zero counts actual quantizer zeros for the assigned decision.

## Separation of reference and evaluation

For normal cyclic prefix on SF5, write u = PCI modulo 6 and v = (u+3)
modulo 6. Symbols 0 and 1 use offsets u,v for ports 0/1 and 2/3
respectively. Symbol 4 (slot 10, local symbol 4) and symbol 8 (slot 11,
local symbol 1) use v,u for the corresponding port pair. Read the proper
CRS sequence in each symbol. Use independently bounded segments on either
side of DC inside the grant. Leave every unbracketed early node unchanged.
Do not alter the original interpolation for the data demapper.

- At symbol 4 update ports 0/1 on the early grid. Each early tone with
  both late neighbors at ±3 receives 50% of the early smoothed estimate
  and 50% of the mean of its late neighbors. Retain the update from
  that symbol onward. Compare A and B with the unmodified symbol 7,
  which is never in the fit, using normalized complex coherence T01.
- At symbol 8 use only alternate late pilots of each port 2/3 based
  on the declared local parity. Adjacent training points are 12 tones
  apart. Interpolate linearly between these points onto the original
  nodes inside the interval, then blend 50% with the original SMOOTH
  estimate. No reserved pilot may affect training, even indirectly.
  For each held-out pilot strictly between training points compare A
  and B via the mean of the two bracketing early-grid channel estimates
  at ±3 with that same raw held-out pilot. Pool over both ports to
  obtain normalized complex coherence T23 for each candidate. The
  held-out tones are within the same symbol, not an independent session.

For each nonempty segment of w resource blocks, n4, n8 and n23 increment
by 2(2w−1), 4(w−1) and 2(w−1) respectively across both ports. Per-row
reports count actual updates and comparisons. Missing contrast, nonfinite
observations, resource failure, unequal component counts or any error
invalidate the evidence, without quietly substituting a valid-looking
zero. Keep one FFT per symbol as in REUSE and one decode attempt.

## Decisions

Count trusted grants after calibration, including negative CRCs. A session
is a quality win if its four medians of paired differences B−A on
D0, D1, T01, T23 are respectively negative, negative, positive, positive.
Report the earlier QUAL to SMT contrast separately. For first attempts
only also stratify success versus failure by reset, treatment, phase,
RV, assignment geometry, K and CFI, and report both denominators and
within-stratum order scores with half weight for ties. Describe the
raw pilot observations separately from channel updates. No after-the-fact
discard, recoding or threshold selection.

Selection requires at least five of eight joint quality wins, at least
18 extra strict pair hits per 176 scheduled pairs per arm, at least
five of eight strict session wins, 760 positive two-step intervals,
all expected captures and audits, no fallback, conflicts, errors, SF6
veto or negative-control event including alt at or above 0.25 in either
probe phase. If selected, and only then, use independent 2323 resets,
inversion 0000, eight calibration followed by 96 continuous B with
the original HOLD requirements in each reset. Zero simulation results.

## Contract for the three staged components

Astra proposed the experiment, Sol B approved its design. Pair parity
and switch of arm can be associated. No causal inference for parity.
The C and host logic use a separate LATE audit. LATE is active only for
postcalibration granted slots. No claimed measures for calibration.
For a calibration row all fields after i are zero. On missed observations
after calibration retain only b and parity. No real measurement is inferred
from these zeros. Store only 9 uint16_t per slot after JOIN in g_x0.

late_phy.py defines DECL as the identical C interface for both files
and transform(text) over make_reuse.downlink(text, shadow=False).

    struct late_row {
        uint16_t flags, d0, d1, t01, t23a, t23b, n4, n8, n23;
    };
    extern struct late_row *late_current;

Flags bit 0 b, bit 1 applied, bit 2 parity, bit 3 err. Application
sets b and parity, supplies late_current only after calibration during
inspection, clears it afterward. PHY marks err before attempted processing,
sets applied to b for a finished grant and clears err only after all
checks pass. Application zeroes missed rows except for the assignment.
Each LATE line printed after SMT and before RUSE has integer fields

    i b applied parity err d0 d1 t01 t23a t23b n4 n8 n23

Metric scale 10000. LATE.d0 and d1 always refer to B after calibration,
even when A was chosen for decoding. Dedicated host checks all original
reports, continuous SMT assignment and LATE design independently.
