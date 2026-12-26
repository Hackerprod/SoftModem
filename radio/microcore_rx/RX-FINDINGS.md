# SF0 reception on MicroCore

The host always enables normalized selection. The sss counter records classical acceptance before that selection. norm_matches counts normalized acceptances. Both counters describe the same acquisition stream. fast stops at the first accepted group and defers the two PSS probes. norm completes the scan first. This comparison cannot isolate latency from all other differences between the modes.

| Evidence | Runs | Bursts | PSS | Classical SF0 | Normalized SF0 | Confirmed fixed MIB |
|---|---:|---:|---:|---:|---:|---:|
| [Previous](trials.json) | 6 | 259 | 48 | 0 | 3 | 2 |
| [Alternating fast and norm at 2165020 kHz](paired.json) | 8 | 288 | 53 | 0 | 2 | 0 |
| [Fast at 2165000 and 2165020 kHz](repeat.json) | 4 | 288 | 60 | 0 | 0 | 0 |

All 161 G records together yielded 0, 5, 0, 0 accepted candidates for classical, normalized and the two permuted controls. No threshold was changed. In the 12 new runs, 81 of 106 present raw candidates fell below the classical SSS metric cutoff. Rejection counters overlap. Raw winners may differ from the normalized selections.

Paired runs 4 and 6 passed both PSS probes but decoded no MIB in 16 attempts each. The first scheduled opportunity was 5770 and 7300 ms after the selected reference. Previously confirmed runs had ages of 940 and 870 ms. A previous miss also occurred at 1710 ms. There is too little evidence to infer a timing cutoff. A useful follow-up would measure reference drift on the same captures with and without timing refresh while holding acquisition mode constant.

Run python -B -m unittest test_compare_rx.py and python -B compare_rx.py paired.json in this directory. Repeat with the other logs. Boot ID 9d5291c2 and free heap 8344288 bytes matched before and after the new series. Every new cumulative Monogoto event query returned zero. The plugin only received broadcast signals.
