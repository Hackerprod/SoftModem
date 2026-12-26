# Compatibility of the recorded public broadcast profiles

Astra A / Sol B / Luna C / Sol D. Run python -B profile_audit.py.
The 15 manifest entries matched. The main series and the earlier paired
shadow benchmark are separate. No new radio test was performed.

| Series | Resets | Final 50 PRB and four ports | Resets with valid SIB1 | Valid / captures |
|---|---:|---:|---:|---:|
| a | 9 | 9 | 5 | 14/108 |
| b | 9 | 9 | 4 | 12/108 |
| wrap | 3 | 3 | 0 | 0/108 |
| check N | 4 | 4 | 2 | 15/48 |
| check W | 4 | 4 | 1 | 10/144 |
| Main | 29 | 29 | 12 | 51/516 |
| pair, separate | 9 | 9 | 6 | 23/108 |

The trace arrays are empty. The recorded mask.confirmed counter gives
one confirmation per reset for the selected branch. The two flags are
snapshot values, not counts of independent transmitters. In make_broadcast.py
the assignment precedes a gate requiring both flags for SI processing.
The data therefore cannot estimate how many other profiles are available
or compare SI reception between profiles. The reference cell scanner's
four-port support does not imply user-plane support.

NoModem reference: local c47d28d62d4e1b0a96826e987c8fd857d81acecb and
[upstream guide](https://github.com/jonathanmuller/NoModem/blob/9d2c0de44b8a285ef93622aacff0a7deec94aa25/docs/getting-started.md#L85-L91).
Neither documented data profile matches the observed four ports. This is
not proof of a hardware impossibility. The initial request structure, both
serialization functions and write_bits in registro/frame_budget match
the newer source after newline normalization. This only covers those
definitions. No production code or firmware was updated.

The operator read for 2026-12-25 03:25:00 through 2026-12-26 03:25:23 UTC
returned zero events, one active subscription and zero monthly bytes.
There was no operator test in this cycle.
