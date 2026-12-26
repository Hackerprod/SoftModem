# ChipCell comparison on ESP32-S3

## Protocol before collection

The unit is one reset. Run two batches of six, alternating the same two existing tunes as slope. Preserve failed acquisition in the denominator. Each selected reference receives 24 scheduled opportunities with a minimum spacing of 11 frames. Report strict and provisional groups separately. No cross-session, cross-branch or provisional-to-strict confirmation. Only aggregate telemetry may leave the board. No changes to the bootloader, partition table or persistent calibration.

Compare branches on the same samples. Bit 0 is the original CP with nominal fallback, 1 nominal, 2 previous negative slope control, 3 current matching PSS/SSS, 4 a projection from preceding references, 5 the projection with robust frequency calibration and 6 a held timing correction. Preserve unavailable arms as missing and report their coverage. Also report the original on matching opportunities. Confirmation requires a previous compatible valid MIB and correct frame progression. Primary outcomes are confirmed slots divided by scheduled slots and confirmation at the last slot. Secondary measures are valid slots, longest gap without confirmation, paired discordances and per-session errors. Do not claim improvement from a single session or from better conditional results with reduced coverage.

The question is whether using measured time rather than only a scheduled index improves the continuity of the public MIB. Distinguish the correction for sample position from projecting a future window. Keep the existing decoder and acquisition criterion. Apply frequency calibration only when enough eligible observations exist within this reset after LO adjustment. No deliberate RF transmission, network registration or subscriber information. Do not run the ChipCell base station.

## Provenance

ChipCell commit 7e934e4a6901b243a9d4ccabe1f371c827599d0b, main/cal.c and main/cal.h (GPL-3.0-or-later), informs the timestamp, SFN consistency and frequency-window logic. The median period timing predictor is an experimental extension. NoModem provenance and ESP-IDF setup are in README.md. Public broadcast reception only, no foreign board image or waveform assets.

## Localization follow-up

Initial wide searches sometimes took 69 frames between reads, despite a minimum spacing of 11. The initial telemetry stores INT_MIN when elapsed cycles exceed INT_MAX (8.95 s). The physical predictor still uses uint64. Evaluate a separate build with uint64 telemetry and an explicit reason for missing references. It scans the physical start range of 0 to 640, both CIC phases, the selected root and current base residual. Require the same PSS minimum, complete SSS comparison including alternatives, minimum and ratio, selected PCI, SF0 and normal FDD. The acquisition scan stays unchanged. Run two further batches of six with the same controls. Compare timing across batches descriptively only. Channel conditions and branches tried may vary. Stage 1 is no eligible PSS, 2 insufficient SSS, 3 incompatible identity or layout or subframe, 4 accepted. Stage 0 is no measurement.

## Peak-only diagnostic follow-up

Run six resets and one repeat of six if the first batch has less than two strict sessions with eligible projections or less than two distinct sessions confirming any projection. Do not select the better batch. Keep the seven previous arms, stage and original selector. The extra arms 7 and 8 are diagnostic only. They use the current filtered peak of the expected root or a prediction from two or more past such peaks, even if SSS could not verify identity. The peak alone cannot identify a cell. Require both ordinary consistency and physical-time SFN consistency. The projected peak of arm 8 checks internal consistency only. Exclude both arms from calibration, strict confirmations and acquisition. Record an independent on-device synthetic boot check, separately from live measurements.
