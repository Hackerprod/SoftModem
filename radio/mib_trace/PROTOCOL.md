# PBCH loss diagnostic

One ESP32-S3, immediate normalized selector and up to 72 search bursts after each reset. The two existing receiver settings alternate. Each set has six sessions including failures and each selected reference has 24 scheduled opportunities. Keep the same receiver gain, reference rules and MIB consistency tests. Use aggregate trace fields only. No cell identity, MIB fields, absolute frame numbers or raw samples are stored.

## Primary plan and repeat

Decode each capture with four separate histories. Bit 0 uses the refined CP position or the nominal fallback with the original base CFO. Bit 1 uses nominal timing with the same CFO. Bits 2 and 3 repeat these choices with independently measured prefix CFO only when centered power correlation exceeds 0.36. A successful bit requires a valid CRC and usable fields. Confirmation needs two observations on distinct frames with matching bandwidth, antenna ports and PHICH plus consistent SFN advancement within a single branch. No pooling across sessions.

## Secondary frequency contrast

The exploratory fourth session suggested a coarse positive offset near 4 kHz. With fresh sessions only, test base, base + 4000 Hz, base - 4000 Hz and base corrected for PLL quantization on identical captures. Keep the CP gate unchanged for telemetry. These are diagnostic controls fixed before the secondary series. None depend on winning a CRC. The PLL model rounds the desired synthesizer frequency to whole kHz and converts its signed difference back to RF. Subtract the change in the reported residual, not the absolute residual twice. This register estimate does not measure absolute RF error.
## Timing contrast

Six new resets, 24 opportunities per acquisition. All use the same base CFO. Compare per-capture CP with nominal, then hold the first nonzero in-range locked offset from a previous opportunity and compare its two signs. The first observation cannot be counted as evidence for the frozen offset. Exclude out-of-window starts from the matched comparison. The 11-frame minimum spacing is intended to vary the relative index modulo four. Verify actual gaps rather than assuming a specific cadence. Relative phase alone cannot identify an absolute broadcast segment. A change in cadence also changes total observation time.

## Combined diagnostic

Six independent sessions with unchanged strict acquisition. After a complete error-free sweep with no strong selector result, one highest-scoring weak FDD candidate may enter the PBCH diagnostic only. Preserve matches=0 and tag hypothesis=1. Never average across candidates. Keep the independent probes and the same MIB criterion. Bits 0 through 3 are the timing comparison. Bits 4 through 6 are the positive, negative and PLL controls using bit 0 timing. Keep weak and strong results separate. The best available time may differ between these groups.

## Prospective slope test

The exploratory timing session 3 showed movement of the CRS timing estimate. Use the median slope for measurement pairs with the same rounded 1096-sample quotient of delta + cp - nominal. Of the 37 dependent pairs, 28 came from one group. The reference never confirmed subframe zero in that session. Thus the fitted magnitude of 23.8636 samples/s is a hypothesis, not a validated clock estimate. Prespecify six new sessions with both signs, current CP, nominal, frozen offset, offset with each slope and nominal with each slope. Apply only after the origin observation, using elapsed time on the ESP32-S3 and no change to the actual oscillator. Report each branch and restrict comparisons to shared opportunities. Do not reuse a seed after reset.

Two additional six-reset series used the identical slope image. The first followed a series without strict acquisition. The second checked repeatability after the first strict success. These are exploratory replications, with no retuning or pooling of weak and strict references.
