# SMOOTH paired channel estimation on public SI

Astra A proposed, Sol B approved before the physical run. Common front
end TRACKED with unweighted LLRs throughout. No POWER gain. A retains
the original early pilot estimates. B replaces only interior estimates
on each of the four ports with (left + 2 * center + right) / 4 using
the original values. Do not cross a grant boundary or DC. Copy all
outside estimates and both endpoints of each segment. Interpolate
as in the original path. Compute SFBC on identical samples for both,
preserving the 2/P gain when P exceeds 1e-9, zero otherwise.

QUAL contains the original A D0/D1 and raw pilot observations. On every
assigned public grant also record B D0/D1 before demapping and B T01
between smoothed early H0 and raw later H7, ports 0 and 1. Both use
the same late samples, never inputs to the early estimate. F01 and F23
remain raw. Tracking, control, CRC, UPER, SF6 and combining unchanged.
Only the assigned arm supplies the demapper, one turbo decode, no
additional FFT. This pairs quality measurements, not CRC decisions.

Schedule 23232323 inversions 00111100, first eight A calibration,
then 44 pairs ABBA/BAAB. No replacement. Count a quality win if the
medians of paired B minus A on all trusted post-calibration grants
from both arms regardless of CRC simultaneously give D0 < 0, D1 < 0,
T01 > 0 in the same reset. Need at least five of eight quality wins.
Require also +18 strict pair hits among 176 planned per arm, at least
five strict session wins, 760 nominal two-step intervals and no errors,
anomalies, conflicts or SF6 vetoes. Missing resets and ties never win.
If selected, confirm across 2323 independent resets of 104 positions
as in HOLD with assignment B for the last 96 of each.

Public passive RX only. No signals, identities or payloads saved.
The inherited startup fixture sanity check is separate from all physical
observations. No simulated observation is an input to these results.

Each SMT line before GRID contains i b applied err n0 n1 d0 d1 t01
interior zero, using ten uint16_t values after i. interior counts the
total filtered pilot estimates across all four ports. zero counts
components quantized to zero in the chosen arm. Without a grant, all
except i and the scheduled b must be zero.
