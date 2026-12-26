# ChipCell timing adaptation on ESP32-S3

[Protocol](CHIP_PROTOCOL.md) ? [Results](CHIP_RESULTS.md) ? [Images](CHIP_SHA256SUMS)

## Reproduction

The pinned build inputs and ESP-IDF version are in README.md. Use rebuild.ps1 with a different empty staging path per variant. The source snapshots chip_main.c (chip), chip_local.c (local) and chip_probe.c (probe) match the separate images tested in this order. Common chip_clock.h adapts the physical time check and estimator from [ChipCell cal.c](https://github.com/whstudio123/ChipCell/blob/7e934e4a6901b243a9d4ccabe1f371c827599d0b/main/cal.c) under [GPL v3 or later](CHIPCELL-LICENSE). Changes include a 240 MHz cycle counter, 16 MS/s ADC positions, a 15.36 MS/s decoder grid and 24 observations maximum. The input frequency estimate comes from the existing FDD PSS refinement. This does not port the S31 TDD signal processor. The experimental median timing projection is additional. Each prediction uses only earlier intervals. The held offset uses the first validated reference. The schedule still projects the original frame grid.

Run test_chip.c with MSVC in C11 mode. The probe image performs a synthetic frequency and timing check before READY. Reproduce the checks on existing telemetry with Python and pyserial.

~~~powershell
foreach ($v in 'chip','local','probe') {
    python -B audit_chip.py "$v.bin" "${v}_a.json" "${v}_b.json"
    python -B replay_chip.py "$v.bin" "${v}_a.json" "${v}_b.json"
    python -B sessions_chip.py "$v.bin" "${v}_a.json" "${v}_b.json"
}
python -B stats_chip.py chip local probe
~~~

For new recordings, use collect_chip.py, collect_local.py or collect_probe.py with the serial port, corresponding verified image and a fresh JSON path. Use only the receive-only images. The file hash alone cannot attest the board. Each flash was independently verified at the application offset. The original wide build omits relative timestamps beyond INT_MAX. Replay stops at the first such value in each affected session. The counters for these slots remain available. The two subsequent builds use unsigned 64-bit elapsed cycles. No absolute times, cell IDs, MIB payloads or raw radio data are exported. The host verifies consistency of attempts and timing projections but cannot decode omitted samples.

For audit output, paired wins and losses are confirmations on common opportunities relative to branch 0. A confirmation means coherence with an earlier valid reading in that same branch and reset. It need not be consecutive. Longest gaps count scheduled slots without confirmation, including unavailable branches. Millihertz values are signed and timestamps are relative cycles.

The local clone containing the pinned NoModem commit is ../microcore_rx/.temp/NoModem-review-21, distinct from the older top-level checkout. The preserved git archive D:/SkynetScratch/sib21/source.zip carries that same commit ID. The 196 expected inputs after applying the overlays and final probe source match the staged files in D:/SkynetScratch/rxpair/src byte for byte.
