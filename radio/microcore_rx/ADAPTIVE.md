# Adaptive clock tracking on MicroCore

The ESP32-S3 estimates signal timing locally. It listens to broadcast signals and uses no SIM credentials. The generic MicroCore repository stays independent of this optional host. Follow the [receiver prerequisites](README.md).

## Build and run

In an ESP-IDF PowerShell session from this folder, assemble the optional host in an isolated directory.

```powershell
$core = 'D:\Projects\SKYNET MicroCore'
$build = 'D:\SkynetScratch\mcrx01'
python prepare_adapt.py $core $build
idf.py -C $build -DIDF_TARGET=esp32s3 build
$plugin = (Resolve-Path .\lte_adapt.c).Path
Set-Location $core
.\microcore.cmd build $plugin
```

On the test board the original partition table was verified before and after writing only the application at 0x10000. The final host is `bin/adapt.bin`, SHA-256 `1F55ED39E15742182EAFB9C721D656423647452CF02BAB449BC97C283A26531E`. The host also exports the earlier RX, drift, pair and hold APIs. Use these commands with the adaptive host installed and COM4 set to your USB serial port.

```powershell
$env:MICROCORE_PORT='COM4'
.\microcore.cmd restore lte_adapt
.\microcore.cmd run lte_adapt 2165000 6 -8840 0
.\microcore.cmd run lte_adapt 2165000 6 -8840 1
```

Use `install out\lte_adapt.elf` instead of restore for the first installation. Arguments are frequency in kHz, acquisition rounds, initial signed drift in parts per billion and the reference pause flag. Both schedules start with identical settings. There is no estimator state shared between commands.

## Method

- Fit a line through the most recent six accepted timings using median pairwise slopes and a median intercept. Measure error before updating. A rejected observation leaves the model unchanged. The moving history ages out the initial phase reference.
- Acquisition requires normalized SF0. During tracking a strong reference from the same PCI can update directly. A weak reference requires two separate observations of the same PCI, SF0 and normal FDD layout, with each timing innovation below 2 microseconds in magnitude and their difference below 2 microseconds. A strong rival vetoes the update.
- Each 70-second run schedules 28 reference epochs. With pause enabled, eight epochs from 21 through 38 seconds are withheld. This simulates loss of timing feedback while reception continues. The test never uses MIB outcomes to train the clock.
- Every five seconds, alternate four physical captures per schedule across different nominal frames. Evaluate both predictions on each buffer. Only predictions that fit can be compared on the same samples. Track frame deltas on the nominal grid. Count a window only with at least two valid readings, coherent interblock SFN progression, valid bandwidth and port count, no errors and no successful one-frame-shifted negative control.
- Check the logs with `python -B analyze_adapt.py` in this directory. The two lists for frozen and adaptive contain valid reads, confirmed windows, valid counts by window and confirmation ages. The overlap list contains eligible common buffers, frozen-only successes and adaptive-only successes. Failed acquisitions appear separately. Run `cl /std:c11 /I "$build\main" test_adapt.c` in a Developer PowerShell and execute the resulting test program for synthetic checks.

## Recorded 70-second trials

The [initial profile](adaptive_baseline.json) used strong references only. It produced two references from 28 probes and zero verified windows on its first run. A corrupted serial line invalidated the next run. Both are excluded from the revised results. Serial output was redirected to disk for the revised profile.

The [revised logs](adaptive_trials.json) contain six attempts. Three acquired and completed all 14 windows. No gap was requested in runs 3 and 6. These are different acquisition conditions, so differences across rows cannot be attributed solely to the pause.

| Run | Frequency in kHz | Seed in ppb | Reference updates | Frozen reads | Adaptive reads | Frozen windows | Adaptive windows |
|---|---:|---:|---:|---:|---:|---:|---:|
| 3 | 2165000 | -8840 | 22/28 | 21/56 | 33/56 | 7/14 | 10/14 |
| 5 with pause | 2165000 | -8840 | 12/20 | 5/56 | 53/56 | 1/14 | 14/14 |
| 6 | 2165020 | -8400 | 12/28 | 2/56 | 46/56 | 1/14 | 11/14 |

Of the 264 buffers where both start predictions fit, 139 had only an adaptive success and one had only a frozen success. In the pause run, accepted updates occurred at 18.49 and 46 seconds. The other two runs experienced gaps in successful decodes. The 70-second endpoint was verified twice in three acquired trials.

## Three-minute session

Use `prepare_long.py` in place of `prepare_adapt.py` to build the extended host, then build and install `lte_long.c`. The extended image is `bin/long.bin`, SHA-256 `860EA28EFAA061643111C0683C6C476BC446C321C35AC7459398513E05AB8D43`. The initial and extended builds have separate artifacts.

```powershell
python -B run_long.py $core COM4 2165020 6 -8840 session.txt
```

Use a new output filename for each attempt. The runner issues three sequential 60-second commands through one serial link. Only the first performs acquisition. The RAM session expires after 15 seconds of inactivity between segments. A missing window invalidates the audit. A long session measures periodic broadcast reception over one clock history. There is no continuous sampling or data connection.

## Extended board results

Run `python -B analyze_adapt.py adaptive_trials.json long_trials.json extended_trials.json` and `python -B -m unittest test_tracking.py test_compare_rx.py`. The raw serial output in the first long run splits one PROBE tag at second 168. The parser joins only the split tag and does not reconstruct values.

| Log | Acquired | Frozen valid reads | Adaptive valid reads | Frozen confirmed windows | Adaptive confirmed windows | Median absolute timing error on strong references, fixed / adaptive |
|---|---:|---:|---:|---:|---:|---:|
| [2165020 kHz, -8840 ppb](long_trials.json) | 1/2 | 32/144 | 43/144 | 10/36 | 9/36 | 2.747 / 0.174 us |
| [2165000 kHz, -9100 ppb](extended_trials.json) | 1/4 | 14/144 | 117/144 | 4/36 | 29/36 | 27.538 / 0.197 us |

Each acquired session recorded one acquisition, 72 reference epochs, 36 windows and 288 physical buffers across three segments. The board reported no late windows, capture failures, shifted-frame confirmations or resets. The minimum reported free stack was 6152 bytes. Boot ID c6cde25f and free heap of 8347540 bytes were observed after both completed sessions.

The first run lost confirmed adaptive decodes after 85 s despite a reference update at 168 s. In the second, the first accepted update arrived at 51 s after a timing error of -11.0875 us. All 26 windows from 55 through 180 s confirmed, with 104/104 adaptive reads valid. The control last confirmed at 20 s. On the 412 shared buffers where both predictions fit across both long runs, 118 succeeded only with adaptive timing and six only with the frozen clock.

Different tuning, different seeds and changing reception conditions prevent attributing the difference between runs to a particular cause. Strong-reference timing errors are conditional on successful reference identification. A good timing fit alone did not guarantee continuous MIB reception. The receiver held carrier correction fixed within each session. No uplink or SIM registration was attempted. All event queries returned zero events.
