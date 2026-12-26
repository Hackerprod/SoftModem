# PORTS · Separating pilot updates for public SIB1 on the ESP32-S3

A diagnostic experiment with four physical treatments and a common
early smoothed reference. No promotion or confirmation is possible
from this diagnostic series. LATE and REUSE keep their prior results.
No change to RF setup, front end, TRACKED, thresholds, SI validation,
controlled negative checks, quantizer, combining or reference timing.
Public broadcast only, no transmission, credentials, private traffic,
location or signal samples. The inherited fixture contributes no evidence.

On each post-calibration grant compute both out-of-fit measurements
as in LATE. T01 evaluates predictions before and after the symbol-4
refresh against symbol 7. T23 compares both predictions against the
same reserved symbol-8 pilots. These two diagnostics are measured even
when that update is disabled for data. The sign of a change in pilot
coherence cannot by itself establish successful data decoding.

Between slots 0 and 7 the original calibration is retained. For each
later scheduled pair the treatment stays fixed in both slots, even
when a slot is missed. All scheduled slots stay in the denominators.
Only the active branch passes to the single decoder. QUAL and SMT
retain their meaning as in LATE. Observe D0 and D1 on the active
estimate as well as on the identical samples with early SMOOTH.
Report the 00-versus-00 negative control, the isolated 10-versus-00
and 01-versus-00 paired effects on their respective observations,
and the 11-versus-00 paired effect. The interaction across different
scheduled assignments is not a same-sample effect.

## Assignment

The four printed labels 00, 10, 01 and 11 denote whether the receiver
uses the updates of port pairs 0/1 and 2/3, in that order. Internally
store each first bit as the least significant bit of an integer mask.

Use eight resets with modes 23232323, inversions 00111100 and 96
opportunities each. Use this exact plan for i >= 8 with integer division.

    p = (i - 8) // 2
    g, k = divmod(p, 4)
    mask = ([0,1,3,2][k] + 2*g + 2*(mode-2) + inv) & 3
    parity = ((k >> 1) ^ (g >> 1) ^ inv) & 1

Each block of four pairs uses all four masks once. Each reset has
11 pairs per treatment. Each treatment has 88 scheduled first
observations, 44 with each pilot fitting parity. Within a treatment
each block position occurs 22 times over the full schedule. Across
the 344 transitions between consecutive pairs, every directed switch
between two distinct treatments occurs 22 times and every self transition
occurs 20 times. Do not infer that conditions or histories are independent.
Do not combine across pairs. Report parities and clock modes separately.

The early T01 from SMT and the late T01 of the refreshed prediction stay
available for every grant after calibration. Record T23 before and after
refresh in the same way. For 00, D0 and D1 must be identical to SMT.
For 01, D0 must remain identical since symbol 8 has not yet been observed.
Any discrepancy is an instrumentation failure, not an observation to drop.

## Diagnostic rule from Astra

Evaluate every assigned observation with trust after calibration, whether
or not it passed CRC. Require valid counters on every assigned observation,
all 768 physical opportunities and controls, all 760 positive two-step
intervals, no fallback, mismatches, negative control flags in any phase
or other violations of the existing PROBE, REUSE and SI checks. If any
of these fail the result is descriptive only. No retries or replacements.

Primary hypothesis is the isolated update on ports 0 and 1. For each
single update, require in at least five of eight resets both a negative
median paired change in D1 and a positive median paired change of T for
the associated ports. Require strictly more first-slot strict acceptances
than 00 in at least five resets, a positive overall gain in these first
observations on 88 planned per treatment and no overall net loss of
strict pairs. Use the same conditions for both updates together, with
the quality vote requiring both D changes negative and both T changes
positive in the very same reset. In addition, 11 must beat each simple
treatment on the total number of valid first observations to justify its
extra work. An eligible 11 has priority, otherwise select the eligible
single with more first acceptances, breaking ties in favor of ports 0/1.
If none qualifies, select none. No missing or tied reset may vote.

Any nomination requires a separate, new comparison against the original
unfiltered path before any promotion. Require the full +18/176 pair gain,
at least five reset wins, five joint D0, D1, T01, T23 quality wins on
identical symbols against unfiltered predictions, all 760 two-step
intervals and all inherited controls. Only after selection use HOLD.


## PORTS wire contract and implementation

Use make_ports.py over make_late.late and ports_phy.py over
make_late.downlink, conserving the nine uint16 fields of struct late_row.
Wire row PORT replaces LATE with keys in this order

    i mask used parity done err d0 d1 t01 t23a t23b n4 n8 n23

Flags in C are mask bits 0..1, parity bit 2, err bit 3, actual mask
used bits 4..5, done bit 6 and all upper bits zero. With no grant after
calibration keep only mask and parity. At calibration keep only i.
For grant after calibration require done=1, used=mask, err=0, valid
counts for both predictions even with neither active. On a fault set
err=1 and never use the corrupt row as evidence.

Generate both later predictions and both held-out comparisons on every
post-calibration grant. Select changes to SFBC only when building the
third set of pair sums. At s4 set X to the refreshed estimate for
bit 0, otherwise to the early SMT sum. Copy the early Y as before.
At s8 preserve X and update Y for bit 1 or copy the unmodified early
SMT sum. Compute the same gain in each case. Apply the third set from
symbol 4 onward, including treatment 00 as an identity reconstruction,
with its own accumulation. Check D0 and D1 against SMT for 00, D0 for
01. Assert the equality both in firmware and on the host. This is a
consistency check of the third processing path, not an independent
equalizer implementation. No additional FFT or turbo, buffer or second
quantization. Keep the separate real control checks in both phases.


Counts H0,H1,H2,H3 denote strict first observations in integer mask
order. Descriptive factorial contrasts are (H1+H3−H0−H2)/176 for
the first port pair, (H2+H3−H0−H1)/176 for the second and
(H3−H1−H2+H0)/88 for their interaction. For first-look quality by
acceptance use T01 of the prediction selected by bit 0 and T23 of
the prediction selected by bit 1. D1 includes symbol 7, so an effect
of refreshing at symbol 8 can be diluted.
