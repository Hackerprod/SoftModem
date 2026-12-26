# Clock drift on ESP32-S3 with MicroCore

This local profile uses only LTE broadcast reception. It does not use SIM keys, attach to the network or transmit. Timing calibration is a measurement of this receiver relative to the observed signals, not a factory trim for all boards.

## Board results

Thirty runs across three builds returned successfully. Each Monogoto event query returned zero events. The GPS image remained separate. The last boot was `8b6393a7`. The first drift run logged an already initialized ESP timer, with no capture error.

1. [Initial probes](drift.json) gave four slopes from -8.04 to -8.48 us/s. Eight accepted references from one cell gave -8.74 us/s. It arrived 60.9 us early at 7.01 s and 132.5 us early at 15.19 s. Updating the prediction after capturing on the old grid produced 15 window rejections in 16 tracked opportunities. The separate 1 s run did not acquire.
2. [Paired measurements](pair_trials.json) and [reverse control](reverse.json) acquired twice in six runs at -8400 ppb. Both acquired runs had 16/16 valid corrected reads and 0/16 nominal reads each. Zero slope and reversed slope each had one acquired control with 0/16 corrected reads. Acquisition precedes compensation. These small counts do not establish a difference in acquisition probability.
3. [Long tests](hold_trials.json) acquired four times in six runs. One used -8400 ppb. Three used -8840 ppb from the median of [three fresh sweeps](calibration.json), calculated on the PC. No estimate changed during a hold. The [two final probes](post_drift.json) gave -9.14 and -9.04 us/s. This change can accumulate several microseconds of residual timing error over 30 s. The tests do not isolate temperature, oscillator behavior, multipath or other possible causes.

| Target age | Corrected reads | Legacy reads | Corrected windows confirmed | Legacy windows confirmed |
|---|---:|---:|---:|---:|
| 1 s | 9/16 | 10/16 | 2/4 | 3/4 |
| 2 s | 11/16 | 0/16 | 3/4 | 0/4 |
| 4 s | 8/16 | 0/16 | 2/4 | 0/4 |
| 7 s | 10/16 | 0/16 | 3/4 | 0/4 |
| 15 s | 3/16 | 0/16 | 1/4 | 0/4 |
| 30 s | 3/16 | 0/16 | 1/4 | 0/4 |

The table compares corrected scheduling plus corrected decoding against nominal scheduling with the legacy bias. These are interleaved captures. Cross-predictions on identical buffers are available separately in the raw records. The 30 s success was intermittent. Each window samples a short interval, not a continuous connection. One acquired run at -8840 ppb produced zero valid reads across all six ages. No shifted-frame negative control confirmed. The timing hypothesis is supported, but drift does not explain every failure.

## Reproduce the test

Follow the [RX prerequisites](README.md). In the ESP-IDF PowerShell environment, run the following from this directory.

```powershell
$core = 'D:\Projects\SKYNET MicroCore'
$build = 'D:\SkynetScratch\mcrx01'
python prepare_hold.py $core $build
idf.py -C $build -DIDF_TARGET=esp32s3 build
```

The final host includes all four APIs. Its SHA-256 is `1F0039F18670F5363402AEB879686A82812AD4F75F3B491F19BCD5ED74205609`. Only the application was written at 0x10000 on the verified test board. Preserve its original partition table, bootloader and data. Keep the ELF modules in the desktop cache for restoration after reset.

On that host, run these examples from the MicroCore root with the serial monitor closed. Use install or restore first if the catalog is empty.

```powershell
.\microcore.cmd run lte_drift 2165000 4 -1
.\microcore.cmd run lte_drift 2165020 4 7000
.\microcore.cmd run lte_pair 2165000 5 -8400
.\microcore.cmd run lte_hold 2165000 6 -8400
```

The first two arguments are kHz and acquisition rounds. The last argument is a delay in milliseconds for lte_drift (-1 selects independent PSS sampling), and a signed slope in parts per billion for the others. The example slope is a frozen test parameter.

## Understanding the logs

- `LAG` reports the timestamp-corrected peak relative to the original 10 ms grid. The PSS root alone cannot identify a cell. Use actual ms and divide signed cycles by 240 for microseconds. A negative slope means the peak arrives early. The analysis retains interior peaks with metric at least 0.25 and above an alternate root. Pair slopes span at least a second.
- `REF` requires the normalized SF0 identification to match the acquired cell. The previous prediction is evaluated before accepting the new anchor. The first hit measures initial error.
- `PAIR acquired=0` means the scheduler never ran. Count this separately. `LATE` indicates an age already passed. No missed age is relabeled.
- `BUF cap=0` uses nominal scheduling and `cap=1` advances the physical window by the signed slope times elapsed time. Each buffer is decoded with nominal, slope-corrected and (hold only) legacy fixed timing. The legacy arm subtracts 2100 cycles from nominal time, equivalent to 8.75 microseconds. A -1 validity flag marks a rejected window. At long delays the two predictions cannot both fit the allowed 640-sample start range.
- Histories are independent per target age, physical schedule and predictor. Physical schedules alternate on different frames. The two or three predictions for one buffer use identical samples. The original frame grid determines SFN deltas. A verified window requires valid bandwidth and antenna counts, at least two valid decodes, interblock coherence, and zero shifted-frame confirmations or errors.
- `python -B analyze_drift.py` summarizes the recorded runs. Raw records include per-run event query status. Do not infer connectivity from these passive tests.
