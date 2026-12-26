# In-grant pilot quality and decision dispersion

Physical ESP32-S3. Only public SI reception. Unchanged CROSSMIX schedule
23232323, 96 observations per reset, fixed ABBA or BAAB. Twice, first
exploratory and second confirmation without changing the variant or rule.
No replacement, no simulated samples, no saved signal, payload or cell IDs.
Measure receiver clock, steps 2 except the two switches (3 and 5).
Rate budgets, reassembly, reference control, negative SF6, RV, CRC and
UPER must be unchanged. No extra decoding or FFT. Keep acquisition
failures in denominators. A failed quality check excludes only the quality
observation, never a scheduled opportunity or a decoder failure.

Each slot has one normalized decision dispersion measurement over all
real components x at SFBC output, D = 1 - (sum |x|)^2 / (n sum x^2).
This is a scale independent proxy for QPSK shape, not reference EVM or
bit error rate. A wrong quadrant can give a low D. D0 and D1 cover
symbols before and from symbol 7, respectively. F01 and F23 measure
neighbor CRS coherence in frequency within the assigned PRBs (no DC
crossing) for each port group. T01 measures time coherence between
symbols 0 and 7 for ports 0/1 on the same tones. Coherences use the
magnitude of the combined complex cross product divided by root of
product of the energies. All five metrics are in ten-thousandths.
Principal phase from T01 is in milliradians and wrapped.

Primary comparison uses only the first member of a scheduled pair,
a trusted SI assignment with measured pilot and symbol statistics,
at equal geometry (rb, nr, cfi, k), inferred phase and RV within reset.
Label by strict acceptance. Count matched win probability over all
success/failure pairs within strata (tie counts half). Lower D0/D1
and higher F01/F23/T01 predict success. Fixed per metric rejection of
a weak predictor unless AUC >= 0.60 in at least five of eight resets
in each of two separate series. Unmatched resets cannot vote. No pooled
winner or tuning. Report numbers of comparable samples, strata and AUC.
Descriptive comparisons by session and by combination status use separate
denominators. A sum decision belongs to the pair, not the second signal.
Association is not cause or authorization for automatic deployment.
