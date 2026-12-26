# Dynamic recovery of the sample clock

This passive MicroCore profile extends [clock calibration at acquisition](CONSENSUS.md). It uses the timing of synchronization signals from the selected cell to test whether another estimate can recover the frame boundary when the original clock drifts.

## Design and reference

The [srsRAN 4G tracking loop](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/ue/ue_sync.c#L612-L679) uses observed peak offsets to adjust timing and can return to search after losses. Our implementation works with scheduled bursts. It preserves the original SF0 tracker and observes SF5 in separate free seconds. It uses the same frame convention as the [SF5 acquisition experiment](ACQUISITION.md). No PBCH decode result feeds the timing estimator.

Within each five-second interval the SF0 tracker gets seconds 1 and 3. SF5 probes use seconds 2 and 4. At second 5 the experiment compares two timing predictions on four shared buffers. Both use the same carrier correction and the decoding order alternates. Before recovery activates, identical predictions are a useful control. Report active comparisons separately. A window must include coherent valid decodes across blocks with no negative-control confirmations and no invalid payloads passing CRC.

The receiver task runs on CPU 1 in the optional receive host. The 60-second segment and acquisition fit within its 110-second deadline and the 120-second MicroCore watchdog. The generic kernel neither computes the clock slope nor controls the individual sample offsets.

## Reproduce

Follow the [joint build instructions](JOINT.md#reproduce), substituting `prepare_recovery.py`. Load the matching host and `lte_joint` ELF. Run one segment with `microcore.cmd run lte_joint 2165000 6 -9100 1`. The alternate tune is 2165040 kHz. Keep each complete serial trial as a separate UTF-8 file.

## Timing experiments

- [Fixed slots](recovery_logs/fixed_slot/recovery-20261223040325.txt) lost ten SF5 opportunities when the second SF0 attempt was still processing. A later frame on the SF5 grid is valid if it can finish before the next event.
- [Movable slots](recovery_logs/recovery-20261223040553.txt) measured up to 749.74 ms of processing on the first firmware, above the initial 650 ms estimate. Budget misses and overruns invalidate the run.
- [Normalized search](recovery_fast_logs/recovery_fast-20261223041016.txt) computes only the normalized SSS correlation used by tracking. It still evaluates every root, candidate, layout and cell identity. Acquisition uses the original full search. Across 54 vectors the detector decisions agreed using both MSVC and Zig CC. Maximum SSS differences were 5.96e-8 and 4.18e-7, respectively. The measured SF5 maximum dropped to 671.56 ms, but six slots could not reserve the full 800 ms. Excluded from the performance comparison.
- The revised schedule uses nominal offsets 0.300 s and 2.600 s for SF0, 1.755 s and 4.055 s for SF5, and 5.000 s for the broadcast window. The original second labels identify logical slots. Physical ages come from the cycle counter. The initial SF0 observation may lack a full second of history for estimating a slope. This warmup rejection alone is not evidence of a phase jump.

## Recovery rule

Use strong normalized SF5 selections with the current cell identity and a residual carrier within 7 kHz of the initial correction. A strong rival resets recovery. Keep five distinct epochs. Estimate slope and intercept from the first three with median pairwise slope and median intercept, then test the last two without refitting. Require magnitude at most 30 ppm, less than 2 microseconds of timing error across all ten pairs and both reserved predictions, and pairwise carrier differences below 7 kHz. A failed fit leaves the last accepted model in place. Every new eligible sample moves the window forward.

Capture at the midpoint of the two predicted boundaries with a 20 microsecond lead. Use the actual receiver timestamp to check both starts before decoding. Report uncovered buffers separately. The comparison measures paired decoder performance when both predictions fit in the same capture. Neither branch can claim a win outside that coverage.

## Validated profiles

The [early direct acquisition](recovery_grid_logs/early/recovery_grid-20261223041302.txt) missed the first SF0 opportunity. The final grid projects a direct origin once to the first future frame with the original measured drift. SF5 pair acquisition already performs this projection. A diagnostic run with a missed deadline is never used for performance totals.

- Build with `prepare_recovery_grid.py` for the two-clock profile. [Firmware](bin/recovery_grid.bin) SHA-256 `52A5A74B15E7A6DA37E6277658750BE1BC6FF680574DE9C791CE08F9E483A05F`. The [trial index](recovery_grid_logs/index.json) includes the excluded early run in its own subfolder. Run `python -B replay_recovery.py --grid`.
- Build with `prepare_recovery_joint.py` for the four-way profile. [Firmware](bin/recovery_joint.bin) SHA-256 `4165FBE83F3A74657E58493EFD086F5A82B094DE6A390E2FBC821013D69EE2D0`. Run `python -B replay_recovery.py --joint`. This profile uses two shared captures separated by at least four actual frames. Both must decode correctly for confirmation. The alternative carrier is the median of the three most recent SF5 carrier estimates at the last successful fit. It is an absolute residual after RF correction. No carrier estimate is added twice.
- Use `python -B holdover.py --details` for an offline timing comparison. Freeze the live control slope and intercept at 15 seconds, then evaluate all clocks against later strong same-cell observations before incorporating each one. Errors are conditional on observed signals. This does not switch off any radio signal or prove that the receiver could capture the same buffers without the live clock.
- Run `python -B test_recovery.py` with MSVC in its developer environment. The estimator, rival reset, thresholds, holdouts and reacquisition are tested separately from the physical trials. See `test_recovery_fast.py` for correlation equivalence.

### Two-clock results

Three complete one-minute runs with direct acquisition produced 55 clock fits. All 144 captures were covered. Before activation the two arms were identical on 24 buffers. After activation each decoded 76 of 120 buffers. SF0 confirmed 21/30 windows and SF5 confirmed 20/30. There is no improvement in this series. On the 51 eligible future observations the live control and prior SF5 predictor each had 51 errors below 2 us, while the frozen control had 30.

### Four-way comparison

The [run index](recovery_joint_logs/index.json) contains three additional 60-second captures. Two started through the consensus rescue and one through the original SF5 pair rule. All three completed with 59 fits in total and no missed deadlines. On 12 preactivation buffers all four arms gave the same 11 valid results and 5 confirmations. The following table only counts the 60 shared buffers and 30 windows after activation.

| Timing | Carrier | Valid buffers | Confirmed windows |
|---|---|---:|---:|
| SF0 | Fixed | 39 | 18 |
| SF5 | Fixed | 57 | 28 |
| SF0 | Median | 34 | 15 |
| SF5 | Median | 45 | 20 |

With fixed carrier the SF5 clock gained 18 buffers and lost none. Most of this difference came from one trial. On the third run every active buffer decoded across all four arms. The prior SF5 model stayed within 2 us on all 53 eligible future timing points, compared to 33 for the live SF0 control and 7 for the frozen control. The SF5 timing error had median 0.299 us and nearest-rank p95 0.885 us. The favorable result does not establish superiority for every signal condition. Prefer testing SF5 as a fallback, keeping carrier fixed for this comparison. The board retains all four experimental arms. No production switching policy was enabled.

[Grid audit](recovery_grid_logs/audit.json) / [Joint audit](recovery_joint_logs/audit.json) / [Grid predictions](recovery_grid_logs/holdover.json) / [Joint predictions](recovery_joint_logs/holdover.json).
