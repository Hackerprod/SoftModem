# SSS decision audit

[Protocol](SSS_PROTOCOL.md) ? [Results](SSS_RESULTS.md) ? [Images](SSS_SHA256SUMS)

## Reproduce

Use the pinned source in [CHIP_README.md](CHIP_README.md) with ESP-IDF 5.5.3 and rebuild.ps1. Select sss or cross with a new stage per build. These standalone diagnostic images extend chip_probe.c. The main sources are sss_main.c and sss_cross.c, respectively. Each diagnostic include is appended at build time to the paired sss.c so it can reuse the exact tone extraction. No changes are needed to MicroCore, the original scanner or the existing ChipCell clock header.

With the sss build staged, invoke test_sss.cmd with the staged apps/cell_scan/main directory from a separate scratch directory. The MSVC C11 host control uses NoModem synth.c at known positions and fixed seeds. The FFT search is bypassed entirely and would abort if invoked. The simulator and detector share sequence generation. This checks diagnostic logic, not an independent implementation of the radio standard. The six noise levels in cases 6 through 11 supplement the clean signal, equal rival, high noise, wrong frame half, absent energy and invalid nominal window. See synthetic_sss.log.

Read the existing aggregate logs using Python with pyserial and assertions enabled.

~~~powershell
python -B audit_sss.py sss_a.json sss_b.json
python -B contrasts_sss.py sss_a.json sss_b.json
python -B audit_sss.py cross_a.json
python -B contrasts_sss.py cross_a.json
~~~

For new authorized receive-only trials use collect_sss.py or collect_cross.py with port, verified matching local binary and unused output filename prefixed sss_ or cross_. Each invocation includes all six resets. The stored digest is derived from the named file. Verification against device flash is a separate operation. No raw signals, absolute frame numbers, PCI or subscriber identifiers are stored. Host checks include per-branch histories, counts and timing projections. Without samples they cannot independently replay the RF measurements or decode the MIB.

## Trace

Scores and ps are in millionths. The exact threshold decisions use firmware floats. A mask of 15 covers all four layouts. Flags 1 and 2 indicate passing the score and margin respectively. Bits 4, 8 and 16 indicate missing energy, invalid arithmetic and an unavailable window. Bits 32, 64 and 128 mark differences from the expected group, layout and half-frame. Rank 3 means below second. eq checks a duplicate calculation against the original result for both scores and the winning hypothesis. dt is nominal minus measured position on the decimated grid, in microseconds. dcfo is refined minus base frequency in millihertz. Rival bits 1, 2 and 4 mark differences from the winning hypothesis in group, layout and half-frame. They reveal no absolute values.

| Symbol | Position | Frequency | Weighting |
|---|---|---|---|
| a | measured | refined | original |
| n | measured | refined | normalized |
| p | measured | refined | normalized, permuted |
| t | nominal | refined | original |
| u | nominal | refined | normalized |
| b | measured | base | original |
| c | measured | base | normalized |
| d | nominal | base | original |
| e | nominal | base | normalized |

The first four are common to both images. Normalization divides each complex SSS/PSS product by the square root of the corresponding channel power plus 1% of the mean channel power. This is the pre-existing acquisition weighting from sib_compare/main/sss.c evaluated on a fixed peak. The permutation uses the existing 17k modulo 62 mapping, not an independent noise ensemble. The base frequency is the modeled residual after oscillator adjustment. It is not an independent frequency standard.
