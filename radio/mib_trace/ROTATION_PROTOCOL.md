# Intra-subframe phase

Eight planned physical resets in order 01010101. Retain all failures and
32 planned slots per reset. Same captured samples and public SI assignment.
Compare existing decoding against a phase correction derived from received
reference signals in symbols 0 and 7. These measure a phase change modulo
2 pi. No interpretation as unambiguous oscillator error. Rotate the data
relative to the pilot times of port groups 0/1 and 2/3. Do not propagate
estimates across captures. No soft combining. Public SI only. No TX.

Require a matching unique control assignment, negative SF6 empty, unchanged
CRC and UPER acceptance, no different payloads when both arms succeed.
Document missing estimates and grant failures separately. Primary:
strict valid payloads per 32 planned slots, not just the intersection where
both are evaluable. Select only with at least five strict session wins out
of eight, at least 10 percentage points improvement overall, no SF6 hits
or incompatible common successes. Report actual step sizes because duplicate
processing may slow the diagnostic sweep. Only an independent run in single
mode can establish cadence. If selected, use three 96-slot runs, coarse
order 232, same 40 ms schedule and continuity criteria as PHASE_PROTOCOL.md.
