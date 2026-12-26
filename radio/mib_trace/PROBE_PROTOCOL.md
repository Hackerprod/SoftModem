# PROBE paired split of the two existing 40 MS/s checks

Astra A, Sol B. Only public synchronization and SI in physical RX. No
payload recording, identifiers, private channels, simulation or transmission.
SMOOTH stays experimental. Keep all original downstream acquisition, tracking
and acceptance logic. Eight resets 23232323, inversions 00111100, no retries.
First requested SF is 5 if inv XOR (mode==3), 0 otherwise. Orders are
ABBA BAAB with A starting at zero. Second is the other SF. Align integer
projected_at index with desired parity, staying on the corrected grid.
Use exactly two captures, no later replacement. This crosses order with
mode and inversion but cannot identify interactions independently.

On each bank decimate at 40 with offsets 0 and 20 into separate scratch
areas. Only the phase-zero cs_pss_peak result from each original root
at original CFO at >=0.25 contributes to hits40. No change to the
at-least-one gate. Retain original calculation in line. After both
captures finish, compute diagnostic peaks and compare phase-zero to the
original gate. Inspect two different roots at the same selected lag,
same CFO. These are local controls and do not estimate global false
detections. Use SSS on each declared peak without seeking another peak,
record only whether the inferred identity matches and SF is expected.
Strong means FDD normal, SSS >=0.4 and >=1.8 times second place. Log
relative onset versus planned PSS, not absolute timestamps. Record
diagnostic cost before MIB. Never feed a shadow result back to the receiver.
Clear temporary buffers. Keep every failure and pre-SI loss visible.

Primary directional support for SF0 requires 8 complete matched pairs,
at least 5 exclusive SF0 successes and none exclusive SF5 with original
phase, both orders among wins, no alternate-root local peaks >=0.25
on the phase-zero probes, no identity or timing conflicts among strong
matches and no measurement errors. Report shadow changes separately.
A matching strong SSS with a subthreshold peak is evidence of a weak
present reference. A negative SSS leaves presence unresolved. Order and
sampling effects may interact with propagation. Prior-series age_ms
classifications are retrospective, not ground truth.

Repeat the full SMOOTH experimental comparison in this new acquisition
context, with all criteria of SMOOTH_PROTOCOL.md, no pooled wins,
no changes to quality, scheduling or strict thresholds. If selected,
check four independent 2323 resets with the same dual probe and HOLD
criteria. A diagnostic difference between SFs is not necessary to measure
post-gate quality. A mismatched strong identity, failed local negative
control or instrumentation fault precludes promotion. The inherited boot
self-check remains separate from the live data.

PROBE row per trial and offset, before GRID. Keys i (0 or 1), sf (0 or 5),
phase (0 or 20), step (integer 5ms grid index), ok (bank captured),
hit (phase-specific peak>=.25), peak, lag (CIC windows), dt (return t
minus at in CPU cycles), n (complex samples), alt (max other root same
lag), sss, second, same (nid1 match), half (SSS sf matches), norm (FDD
normal), strong (SSS threshold and ratio and norm), err, ticks (diagnostic
cycles total repeated in each row). Scores peak/alt/sss/second rounded
to millionths. Identity/half are boolean, raw scores determine flags.
For capture failure retain i sf phase step and ticks with all other fields
zero. Four rows when probed, none when no candidate. No derived rule may
open the gate.

The experiment uses make_probe.py for sfprobe.bin and sfprobe.json to
avoid a name collision with an older, unrelated probe.bin. Continuous
images retain probehold names. HOLD uses inversion 0000, so the same
order formula means 0,5,0,5 as the first projected subframe. Scores
at a displayed boundary are rounded, only the on-board hit flag decides.
