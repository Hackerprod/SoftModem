# Joint LTE timing and carrier tracking on SKYNET MicroCore

## Scope and provenance

This is a passive broadcast receiver experiment. It never registers a SIM, transmits a radio signal or establishes an Internet session. The generic MicroCore project is unchanged.

The local reference is a sparse checkout of [srsRAN 4G at 9d2aac7](https://github.com/srsran/srsRAN_4G/tree/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a) under `.temp/srsRAN_4G`. See [ue_sync.c](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/ue/ue_sync.c), [sync.c](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/sync/sync.c) and [ue_sync.h](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/include/srsran/phy/ue/ue_sync.h). The adapter implements the tracking ideas in C for sparse observations on this board. It does not run srsUE. Preserve the upstream AGPL notices and the licenses of NoModem and its dependencies.

## How tracking works

The [adaptive clock](ADAPTIVE.md) schedules captures against the original frame grid. An accepted timing reference provides an absolute PSS carrier estimate in Hz after RF tuning, before digital correction. The carrier loop subtracts its digital estimate once. The decoder applies the opposite rotation. No filter learns from a CRC. Estimates are held between accepted observations and persist across three calls on the same worker.

Each five-second window evaluates seven policies on the same four captures. Order rotates. Histories restart each window. Each has its own count of valid reads, coherent frame transitions and interblock confirmations. A one-frame-shifted negative check must fail. The timing search uses the same CP start for all arms except the intentional phase experiment.

| ID | Policy | Difference from the control |
|---:|---|---|
| 0 | Fixed carrier | Existing adaptive sampling clock, initial carrier correction held |
| 1 | Slow loop | Update by 5% of the PSS innovation above 400 Hz |
| 2 | Median | Last three accepted measurements, time-weighted smoothing with a 5 s time constant |
| 3 | Reverse | Invert the median correction around the initial carrier |
| 4 | Joint | ID 2 plus 10% exponential smoothing of the remaining timing error after the clock fit |
| 5 | Cascade | Initialize filtered innovation from the first sample, then a 5% prefilter below 7 kHz absolute innovation and the 5% loop above 400 Hz |
| 6 | Raw CP | Independent per-buffer carrier from cyclic-prefix correlation over the two slots. Low confidence readings remain experimental and never update the tracking loop |

The shared acquisition gate requires normalized SF0. A weak observation requires a second independent match to the same cell. The digital update additionally rejects nonfinite estimates and absolute offsets above 7500 Hz. The CP-only estimate is modulo 15 kHz. A squared correlation of 0.36 is reported as a diagnostic cut, not a validated reliability guarantee.

## Reproduce

Follow [the RX setup](README.md) with ESP-IDF 5.5.3. Run from this folder in the ESP-IDF PowerShell session.

```powershell
$core = 'D:\Projects\SKYNET MicroCore'
$build = 'D:\SkynetScratch\mcrx01'
python prepare_joint.py $core $build
idf.py -C $build -DIDF_TARGET=esp32s3 build
$source = (Resolve-Path .\lte_joint.c).Path
Push-Location $core
.\microcore.cmd build $source
.\microcore.cmd install out\lte_joint.elf
Pop-Location
python -B run_long.py $core COM4 2165000 6 -9100 trial.txt lte_joint
python -B analyze_joint.py trial.txt
python -B replay_joint.py trial.txt
```

The install step assumes the joint host has already been installed. On this specific board only the application was written to 0x10000 with the original partition table verified before and after. Use restore or update for an existing module. The runner requires a fresh log filename. One run uses a single acquisition and three 60-second invocations with a 15-second session expiry between invocations. The nominal measurement endpoint is 180 seconds. The receiver measures periodically, not continuously.

The initial six-arm diagnostic stopped at 160 s on a CRC-positive payload with invalid fields. The next build recorded late probes and a damaged line with eight captures per window. Both are excluded. In the final build invalid payloads are counted by CRC minus valid, reset the confirmation history and cannot count as valid. No missing fields are reconstructed.

## ESP32-S3 bench results

Application SHA-256 `D29D591AA6F1D8B23008524654E269F6DB2BF2BA59B2A1177B56A7D1224C494F`. The [run index](joint_logs/index.json) includes the diagnostics and the provider event checks. No Monogoto events were returned for these passive runs.

Acquired in 2 of 21 final-build starts. Acquisition failures precede the seven-way comparison. These were sequential tuning probes under changing reception conditions, so the fraction is descriptive only.

### run lte_joint 2165000 6 -9100

[Raw trace](joint_logs/joint-20261223031722.txt)

Accepted 23 of 72 references. High-confidence prefix estimates 0/144.

| Policy | Valid / 144 | Confirmed / 36 | Last confirmation (s) |
|---|---:|---:|---:|
| fixed | 67 | 18 | 135 |
| loop | 81 | 24 | 160 |
| median | 54 | 17 | 160 |
| reverse | 12 | 3 | 15 |
| joint | 56 | 17 | 160 |
| cascade | 82 | 26 | 160 |
| prefix | 0 | 0 | - |

### run lte_joint 2165040 6 -9100

[Raw trace](joint_logs/joint-20261223032529.txt)

Accepted 2 of 72 references. High-confidence prefix estimates 0/144.

| Policy | Valid / 144 | Confirmed / 36 | Last confirmation (s) |
|---|---:|---:|---:|
| fixed | 89 | 25 | 175 |
| loop | 100 | 32 | 180 |
| median | 89 | 25 | 175 |
| reverse | 89 | 25 | 175 |
| joint | 89 | 25 | 175 |
| cascade | 104 | 33 | 180 |
| prefix | 1 | 0 | - |

### Interpretation

The cascade on adaptive SFO confirmed 59/72 windows versus 43/72 for fixed CFO and 56/72 for the simple slow loop. On 288 shared captures it gained 39 reads and lost 9 relative to fixed CFO (186 versus 156). The 3-window advantage over the simple loop is preliminary. Both slow loops reached the final window only in session two. There were no late or missing probes in either completed session. Independent numerical replay reproduced all 72 filter states.

Only two references passed in session two (seconds 3 and 16). The median never filled. This tests holding a correction more than following sustained drift. The 40 kHz change of tuning and time-varying reception prevent attributing better acquisition to that offset. Next isolate the initial SF0 validation and reference rejection rates before changing the carrier loop. No production default has been changed.
