# SoftModem RX for SKYNET MicroCore

Local receive-only experiment for ESP32-S3. Keep the optional radio host separate from the generic MicroCore repository. The host owns the SDR and the CPU 1 worker. The hot-loaded ELF selects tuning, scan length and mode through sm_rx_v1. Changes inside the receiver still require rebuilding the host.

## Build

From this folder in an ESP-IDF 5.5.3 PowerShell session, use a fresh build path without spaces. Requires the neighboring placa_sss_latencia overlay, NoModem c47d28d and SKYNET MicroCore.

```powershell
$core = 'D:\Projects\SKYNET MicroCore'
$build = 'D:\SkynetScratch\mcrx01'
python prepare.py $core $build
idf.py -C $build -DIDF_TARGET=esp32s3 build
$source = (Resolve-Path .\lte_fast.c).Path
Set-Location $core
.\microcore.cmd build $source
```

Only the app was installed on the test board after verifying its original 3 MiB app partition at 0x10000. Preserve the existing partition table and bootloader. The generated partition table differs from the board layout. Tested app SHA-256 is 57EC6CC8450D487FFD916AC5AD8A5196ACAF606B613C1FF982E60418F084A4EE.

## Run with the RX host installed

```powershell
.\microcore.cmd install out\lte_fast.elf
.\microcore.cmd run lte_fast 2165000 6 fast
.\microcore.cmd unload lte_fast
.\microcore.cmd run lte_fast 2165020 6 fast
```

Use update instead of install for a resident plugin. Arguments are frequency in kHz, rounds from 1 to 6 and fast or norm.

## Results

See [trials.json](trials.json) for six runs. Boot 9d5291c2 remained unchanged. Call numbers were 1 through 5 then 1 after unload. Free heap was 8344288 bytes both before unload and after the sixth run. First acquisition logged an already initialized esp_timer. Check the SDK initialization path before long runs.

Three runs passed the cell probe. Only runs 4 and 5 confirmed MIB with fixed branch counts 14/14/1 and 16/16/1 respectively. Run 6 passed the probe but produced no valid MIB. The separate SSS counter stayed zero. These observations do not establish a preferred tuning offset. All six cumulative Monogoto event queries returned zero. No transmission, SIM registration or Internet session was attempted.

Local artifacts in bin include the RX application and plugin. The original GPS backup remains separate. Preserve upstream licensing for NoModem and the receiver dependencies.
