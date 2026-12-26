# LTE acquisition on the ESP32-S3

This passive MicroCore experiment follows [joint tracking](JOINT.md). It looks for broadcast data without transmitting or using SIM keys. A decoded MIB does not establish connectivity.

## Direct acquisition

Build with `prepare_acquisition.py` in place of `prepare_joint.py` using the same [build procedure](JOINT.md#reproduce). Run one segment with `microcore.cmd run lte_joint 2165000 6 -9100 1`. The comparison setting is 2165040 kHz. Each start scans up to six rounds of twelve phases with alternating half-step offsets. A direct SF0 ends scanning. The first segment collects rejection counts in RAM and prints them after measurement. Keep each run in its own UTF-8 log including the final CODIGO line.

Run `python -B analyze_acquisition.py` here to audit the [six baseline runs](acquisition_logs/index.json). The application is [acquisition.bin](bin/acquisition.bin), SHA-256 `113C5A44F414B23CA36FDAEE4D5AC319FCCEFFA6BE32D0FAFBBBD01760FBD72E`.

| Tune (kHz) | Captures | Low PSS | No selected SSS | Selected SF5 | Selected SF0 |
|---:|---:|---:|---:|---:|---:|
| 2165000 | 216 | 176 | 26 | 14 | 0 |
| 2165040 | 216 | 183 | 16 | 17 | 0 |

The scan covers the entire frame. Low PSS outside the synchronization interval is expected. Of 73 captures above the PSS gate, 31 selected SF5 and 42 had no selection. Of those 42 global winners, one was empty and 41 fell below the SSS metric threshold. Diagnostic winner flags overlap. No direct run reached the reference probes. The first trace includes an ESP timer already-initialized message at startup. All six returned zero capture errors.

## Experimental alternate timing

Direct SF0 always takes priority. Only a complete unsuccessful sweep can nominate a pair of consistent SF5 observations. The receive clock projects the corresponding SF0 frame boundary five milliseconds later, then advances it to a future frame. This is a timing hypothesis. Treat PAIR as permission to measure only.

The prespecified primary test uses the fixed-carrier arm (ID 0) alone, with at least two distinct valid buffers in one window, coherent interblock SFN, matching CRC and valid counts, and no errors or negative-control hits. Other arms share the same buffers and cannot be added as independent confirmations. Reject late, dropped or incomplete trials.

Use `prepare_anchor.py` for this separate host and the same ELF with segment 1 only. A fallback session closes after that segment. Run `python -B analyze_acquisition.py anchor_logs` to audit the [eight trials](anchor_logs/index.json). [anchor.bin](bin/anchor.bin) SHA-256 `1ACDFF77A295E5C5AD4A515FE5C39179A6F9C29198E948D1B26BE777B4E3D7B6`.

Of 576 captures, 476 fell below the PSS gate, 57 had no selected candidate and 43 selected SF5. None selected SF0 directly. Six starts had no qualifying anchor. Two started tracking and one passed the primary endpoint.

| Trace | Tune (kHz) | PCI | Accepted references | Fixed valid reads | Confirmed windows |
|---|---:|---:|---:|---:|---:|
| [First pair](anchor_logs/anchor-20261223034249.txt) | 2165040 | 349 | 5/24 | 41/48 | 12/12 |
| [Second pair](anchor_logs/anchor-20261223034406.txt) | 2165000 | 349 | 0/24 | 1/48 | 0/12 |

The second trial rejected 15 weak observations whose absolute timing innovation reached 2 microseconds. Three further starts at 2165040 kHz found no qualifying pair. The tuning effect is unresolved. The first result demonstrates feasibility for one minute of periodic observations. It does not establish repeatable acquisition. No SIM registration was attempted. Provider queries returned zero events across the 14 trial intervals.

The current logs describe the chosen pair only. For the next experiment, record all candidate times and offsets in RAM and replay the pair consistency checks to distinguish no match from competing matches. Log signed timing innovations before considering a change to the clock gate.

See [clock calibration and physical recovery trials](CONSENSUS.md) for the follow-up.
