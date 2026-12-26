# ESP32-S3 | MIB continuity diagnostics

Start with [results](RESULTADOS.md) and the [protocol](PROTOCOL.md). These are temporary application images for the same development board. The radio is used only for passive synchronization and broadcast decoding. The MIB-only images exclude SI, PCFICH and SIB1. The [broadcast experiments](BROADCAST_RESULTS.md) include these public receive paths. There is no cellular registration, subscriber profile or data connection. Only counters and relative diagnostics leave the receiver. The ELF checks establish software scope, not a physical RF emissions measurement.

## Provenance and reproduction

The build uses the [previous paired selector](../sib_compare/README.md) and the [sib21 overlay](../sib21/README.md) on NoModem at 961c3ac1c07193c6ed492eb3cc1704ffa9005651, AGPL-3.0-or-later. See [the license](../sib21/LICENSE) and [third-party notices](../sib21/licenses). The baseline is sib_compare/extended_main.c. Each variant replaces the application entry point. The shared header cp_meter.h contains the new prefix measurement. No changes to the kernel are needed.

With ESP-IDF 5.5.3 active use rebuild.ps1 with -Repo pointing to the pinned clone, -Stage a fresh short directory and -Variant trace, control, timing, combined or slope. The script builds only. Images used in the experiment have hashes in SHA256SUMS. Build metadata can change hashes on subsequent builds. Do not replace the board partition table or bootloader. The recorded image hash comes from a local file. Flash verification was performed separately through esptool.

Use Python 3.11 or newer with pyserial. The collector for each variant takes a port, a verified image file and a new JSON filename. The first image was tested twice and the slope image three times. Run these checks from the experiment directory.

~~~powershell
python -B audit.py results.json trace.bin
python -B audit.py repeat.json trace.bin
python -B audit_control.py control.json control.bin
python -B audit_timing.py timing.json timing.bin
python -B audit_combined.py combined.json combined.bin
python -B audit_slope.py slope.json slope.bin
python -B audit_slope.py slope_repeat.json slope.bin
python -B audit_slope.py slope_check.json slope.bin
python -B summary.py results repeat control timing combined slope slope_repeat slope_check
python -B fit.py
~~~

Run the synthetic meter control in a Visual Studio developer console with cl /std:c11 test_meter.c followed by test_meter.exe. The host tests cover signed offsets including wrapping at the ambiguity limit, missing samples and noise. They do not calibrate the physical RF source.

## Trace interpretation

- k is zero based. frame is a projected index relative to the selected reference. age_ms is the scheduled age. Do not interpret frame modulo four as absolute SFN. Missing telemetry uses INT_MIN.
- nominal and cp are positions on the 15.36 MHz sample grid. One sample spans approximately 65.1 ns. With lock=0 the CP path uses the nominal position. The separate quality field measures the squared normalized CP correlation for the symbols containing PBCH, not the lock test on the earlier symbols.
- Despite their names, base_mhz, cp_mhz and sync_mhz are **millihertz**. Divide by 1000 for Hz. The base is a command rounding residual. The CP estimate is broadband, ambiguous modulo 15 kHz and applicable only when cp_ok is true. The sync estimate also uses prefix timing. These are not independent frequency standards. Scores quality and coherence use a 10000 scale.
- The try, crc, valid, confirmed and error fields are bit masks. The protocol lists the bit assignments per variant. Each branch has its own MIB history. A shared capture is counted only once in the session summary. An isolated CRC is insufficient. Confirmation checks the advance across skipped frames in firmware. Without storing the actual MIB fields the host can check the supporting indices but cannot replay the radio decode.


See [the subsequent ChipCell timing comparison](CHIP_README.md) for the three follow-up images and the [physical results](CHIP_RESULTS.md).

See [SSS decision diagnostics](SSS_README.md) and [the paired physical results](SSS_RESULTS.md).

See [active paired tracking on the passive receiver](TRACK_RESULTS.md).

See [the paired window trial](WINDOW_RESULTS.md) for the follow-up with strict acquisitions.

[Dynamic capture window and paired frequency control](CENTER_RESULTS.md)

[PBCH loss diagnostics and paired frequency controls](PBCH_RESULTS.md)

[Known PBCH signals on ESP32-S3](KNOWN_RESULTS.md)

[Clock drift, interference, noise and paired DC trials](FACTORS_RESULTS.md)

[CFI and SIB1 results](FULL_RESULTS.md)

[SIB1 transport and paired turbo trials](GAP_RESULTS.md)

[SIB1 recovery cost and shared CFI transforms](COST_RESULTS.md)

[Capture scheduling and auxiliary synchronization probes](SCHED_RESULTS.md)

[Dual-core SIB1 timing at 40 ms](DUAL_RESULTS.md)
