# Known PBCH signal protocol

One isolated ESP32-S3 run, no RF initialization. Inject 30 synthetic PBCH blocks directly into the same instrumented MIB decoder. Fixed PCI 173. Cross 1/2/4 ports (segments 0/3/1), valid or flipped CRC and 0, +3000, -3000, +4000, -4000 Hz. For each block use exact, zero, half and inverted digital correction and decoder timing offsets 0, +1, -1, +8, -8 at 15.36 MS/s. 600 scheduled calls, not independent measurements. Controls coincide at zero CFO.

Primary: with exact correction and zero timing error require every valid tuple including SFN, ports, bandwidth and PHICH and every rejection of flipped CRC. Negative returns are bench errors. For perturbations report true matches, false accepts and rejections separately. Report conditional diversity path, port and degenerate rejects. Four-port extension is an internal fixture only. An uncorrected loss recovered by exact compensation shows sufficiency under this model only. No estimator, acquisition, RF distortion, real channel, temperature or mobile session is measured. Positive timing errors see a synthetic zero tail.

## Joint synthetic control

Reuse the 30 blocks and preserve the PBCH tail. Add SF0 SSS and PSS at a common known transmitter offset in the synthetic prefix. Known PCI 173, seed residual 0 Hz. Reuse find_reference without tuning. Four attempts per block, 0 both exact, 1 measured frequency only, 2 measured timing only, 3 both measured. The three measured branches must have stage 4 and in-range start. Count missing references explicitly and run exact control even then. Require full fields for valid MIBs and rejection of all bad CRCs. Compare estimated frequency errors and timing separately. Six blocks share each synchronization prefix. No blind acquisition or propagation model.
