# REPLICA agreement between repeated real components

Astra A, Sol B. Diagnostic only, with the PROBE startup and the full
unmodified SMOOTH crossover. Public SI only, no signal, payload, identity,
absolute timestamp or soft component retained after demapping. Do not use
the metric to accept, reject, change weighting or tune any decision.
No simulated observations. Independent of earlier series. The existing
startup sanity check supplies no observations.

Use eight resets 23232323, inversions 00111100, 96 positions each, eight
calibration then 44 interleaved pairs. Compare two equalizations on the
same public grant before quantization and before combining. Use the actual
circular buffer index jp after skipping dummy positions. Multiply the two
soft components for that observation by its existing scrambling sign s,
then compare each with the first observation from the same jp in that arm.
Never advance the scrambling generator a second time. First, second and
third visits must be checked, with E, Ncb and L=3*(K+4) derived from
the actual assignment. Eligible if L < E <= 2*L with L distinct indices
and E-L doubles and no third visit. Report noneligible cases separately.
For the geometry seen so far, L=972, E=1632, Ncb=1056 and 660 doubles.
This is a prediction to check. A 972-component delay changes the SFBC
port pair and the observation time. Do not attribute effects to a single
port or impairments without a separate control.

Per arm and grant report signed cosine rho = sum(x*y)/sqrt(sum(x*x)*
sum(y*y)), contradiction energy = 4*sum(abs(x*y) when x*y < 0) /
sum(x*x+y*y), opposite sign count among nonzero pairs, and zero-pair
count when x or y equals zero. Signed rho in [-1,1] and energy in [0,2],
rounded to units of 1/10000. Use signs rather than the sign of a rounded
product. Require finite results, positive energy on both sides and at
least one nonzero pair. These are consistency measures, not BER or EVM.

Reserve independent, checked arenas for temporary data and erase each
before rewind even on errors. Use the tail of g_x0 beyond JOIN_VALUES for
96 rows of 20 bytes with static checks on size, alignment and overlap.
A diagnostic failure must be visible and must not change normal decoding.
One REP line per PH before GRID: i ra rb ea eb da db za zb n err.
The two r fields are signed fixed point, e the contradiction energies,
d opposite counts, z zero-pair counts, n doubles and err the status.
All zero except i when absent. err=1 for ineligible geometry, 2 for
allocation, 3 for unexpected mapping or counts, 4 for invalid metrics,
5 for an incomplete measurement. No invalid row is interpreted as a
measurement of zero discordance.

Within each reset consider all trusted post-calibration measurements,
independent of CRC. Require at least five of eight with simultaneous
median B minus A differences rho > 0, contradiction energy < 0 and
opposite fraction d/(n-z) < 0. Separately evaluate whether higher rho of
the selected branch predicts first-look strict acceptance. Use the first
member of each pair, never a combined decode, in identical strata of
branch, phase, RV, rb, nr, K and CFI within each reset. Require AUC >=0.60
(ties half) in at least five of eight resets. Missing and tied sessions
do not vote. Keep all planned observations and report unavailable data.
Require 760 correct positive two-step intervals, complete measured grants,
control integrity and no vetoes for confirmation. Report SMOOTH and PROBE
criteria separately, never pool runs to change a previous verdict.

The host also checks rho + contradiction energy <= 1.0002 to allow
fixed-point rounding and binary32 arithmetic. If there are no sign
disagreements, contradiction energy must vanish and rho cannot be
negative.
