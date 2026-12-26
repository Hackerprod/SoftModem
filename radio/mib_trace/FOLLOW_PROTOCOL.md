# Causal tracking of the in-grant pilot angle, real SI only

Stages FOLLOW and TRACKED. No traffic generation or private observations.
After HOLD missed continuity in three resets, test whether updating
the correction using only past trusted observations reduces the loss.
Use the same measured H7 times conjugate H0 over the SI allocation.
Unchanged digital receiver, no extra FFT or decoding.

FOLLOW: ANCHOR crossover with 23232323, inversion 00111100, eight
calibration opportunities and 44 pairs each, assigned by pair ABBA
or BAAB. A always uses the frozen estimate from calibration. B begins
with that same estimate, then at the start of each subsequent B pair
takes the preceding 8 scheduled B or calibration positions only. The
window counts holes. Never use A or any current-pair outcome. Enter
each eligible prior observation as angle_mrad/1000 + applied_Hz*pi/1000.
Use unweighted circular mean over trusted grants with valid QUAL and
matching phase and RV, independent of CRC. With no valid observation or
resultant magnitude <= 1e-9 keep prior B. Use atan2 in double, convert
to Hz, choose nearest equivalent modulo 2000 Hz to prior B. At an exact
tie keep the principal branch. Clamp unrounded Hz to [-1000,1000],
report saturation and round nearest with halves away from zero. Freeze
throughout the pair and restore the original MIB correction after each
inspection. Reset state at every session.

ANCH telemetry i,b,hz,n,delta. First 8 all zero except i. n and delta
always describe initial calibration on later rows. hz is applied
correction, either delta (A) or updated (B). Report extra flags separately
or by deterministic host reconstruction, checking every applied value.

Same predeclared ANCHOR selection requirements: 176 assigned pairs per arm,
at least 18 extra strict pair hits, >=5/8 strict session wins and >=5/8
lower medians of absolute T01 angle. No positive SF6, contradictory
decisions, replacements or lost timing intervals. Report every reset and
all missing assignments. No change to thresholds for ceiling effects.

TRACKED: separately assess continuous B regardless of crossover outcome,
as an exploratory series without automatic promotion. Four resets 2323
with 8 calibration slots then 96 B slots. B updates on every pair, unlike
interleaved FOLLOW. Apply HOLD criteria, including startup, gaps and all
fixed and sliding windows. No exclusion of failed starts. Quantify signed
residual drift. The test is limited to 3.8 s between evaluation endpoints.

## Transport integrity replication

The first FOLLOW series lost one QUAL line at reset 5. Preserve that
whole series and its failed integrity verdict. Perform one complete
independent replication follow_repeat.json, same binary and original
thresholds, same 8 scheduled resets, without replacing any original
reset. Request a 128 KiB serial queue on Windows. No change to record
acceptance or receiver. Report separately and do not pool. Do not rerun
based on decoding performance.
