# POWER: reliability weighting after SFBC

Public SI reception only, no transmission, no profile or private
data. TRACKED is an experimental common front end for both arms, not
a promotion from FOLLOW. Preserve 8-position calibration and continuously
use the previous 8 scheduled positions from both arms including holes for
causal angle tracking. No dependence on CRC. ANCH.b stays 1 after slot 7.
A and B differ only in scaling the demapped SI LLR before quantization.

Within each grant precompute SFBC channel pairs x,y using identical
interpolation, limiting processing to public SF5 after a grant. P=|x|^2+
|y|^2. Weight B by P divided by mean P across actually mapped pairs, A
keeps the normalized original. Keep symbol components and quality
measurements unchanged. PDCCH, controls, combination and acceptance
criteria remain untouched. Check finite powers, positive mean, resource
count E/4, no silent fallback. Record zero and clipped components.

Eight resets 23232323, inversions 00111100, 96 positions each. Calibration
has weight one, then 44 pairs use ABBA or BAAB selected by reset. Arm
recorded in PWR.b independently of ANCH.b. No replacement or pooling.
Require >=18 additional strict pair hits of 176 scheduled in each arm,
at least five strict session wins, 760 nominal two-step intervals, no
invalid instrumentation, SF6 hits or conflicting decisions. No angle
threshold because the intervention is after equalization. If selected,
confirm in a new 2323 series with 8 calibration and 96 continuous B
observations under HOLD criteria.
