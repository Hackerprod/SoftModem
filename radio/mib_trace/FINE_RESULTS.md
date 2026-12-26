# Fine timing crossover

[Frozen design](FINE_PROTOCOL.md) / [Counters](fine.json) /
[Lead analysis](fine_metrics.py)

Sol D confirmed integrity. No selection, no sustained session.
The eight resets yielded 576/768 received slots with 520 assignments.
Runs 3 and 7 confirmed the MIB but missed both initial 40 MS/s checks;
neither reached the SI loop. They remain in the planned denominator.

| Lead us | Received / planned | Assignments | Valid / planned | CP lock | CP index |
|---|---:|---:|---:|---:|---:|
|8|288/384|254|2/384|79|84-127|
|20|288/384|266|9/384|60|264-314|

No received position exceeded the conservative whole-subframe bounds.
Neither input was systematically clipped. The 20 us lead won two
sessions (run 4: 8 against 2, run 5: 1 against 0). The remaining six
were tied. Advantage 1.82 percentage points. No SF6 hits. Every observed
RV agreed with the MIB-based label. The two lead groups saw equal phase
opportunities but different successful assignments.

The 570 measured intervals span 39.987746-40.012017 ms. The alternating
lead is intentional. The reconstructed schedule grid removes actual
receiver offset differences, while the nominal-lead adjustment leaves
timestamp jitter. Report physical intervals independently. Neither of
the two sessions with messages covered all 12 blocks. The longest blank
runs for those two were 54 and 93 opportunities.
