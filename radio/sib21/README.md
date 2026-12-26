# ESP32-S3 | Public LTE broadcast test

This experiment receives public LTE broadcast data only. There is no modem registration, SIM access or connectivity check. The serial output contains counters. The IQ buffer is volatile. The temporary application replaces only the application image during the test. Do not flash the generated partition table or bootloader.

## Source and scope

[NoModem](https://github.com/jonathanmuller/NoModem/tree/961c3ac1c07193c6ed492eb3cc1704ffa9005651), AGPL-3.0-or-later, includes merged [PR 21](https://github.com/jonathanmuller/NoModem/pull/21). The local overlay ports the measured MIB timing and SF5 CP retry from apps/cell_scan/main/scan.c to placa_cfi. It incorporates components/lte_phy/dl_rar.c with a separate strict CFI diagnostic and an aggregate SI grant counter. The runtime REG tables, four-port processing, sib1.c and cell search come from that revision. Third-party provenance is in licenses, including srsRAN headers at cc8f48a78464c4f1ac70201073279296caa827fd. The two antenna port register test is a host control only.

This is an adaptation for 50 PRB, four antenna ports, normal CP and FDD. The app has no network stack entry points for joining a network. It uses the ESP radio PHY in receive mode. The linked calibration library includes force_txon_mode, called with zeros to disable TX. The build checks for SDR TX and DAC symbols. This software review is not a physical emissions measurement.

## Acceptance

- Each series schedules six serial commands. Nominal uses seven rounds of six bursts. Alternate uses sixteen rounds with the prior +40 kHz setting. Series are sequential, with different acquisition budgets. They cannot establish causal differences.
- Strict requires a strong SSS. The other variants use upstream weak candidates provisionally. Local selection gives strong candidates absolute priority and discards provisional estimates on the first admissible strong observation.
- Two matching MIB observations must have a consistent frame advance. A public SI attempt additionally requires a positive independent sampling-rate probe and a supported MIB. No inferred confirmations from a PSS peak.
- cfi_sync counts strict CRS evaluations. p_sync tracks the separate PSS path. Wrong-subframe hits invalidate votes. The up counters are diagnostic high scores from the upstream correlator, never strict votes. SI uses only the broadcast SI-RNTI and follows its own upstream PCFICH hypothesis. A grant, transport CRC and SIB1 field parse are distinct outcomes. The parser reads the initial fields through band, not every extension.

## Reproduction

From an ESP-IDF 5.5.3 PowerShell prompt, run rebuild.ps1 with -Repo pointing to the pinned NoModem clone, -Stage a fresh short directory and -Variant strict, weak, early or stack16. Each build uses its own directory. Images from the actual runs are under bin. Paths and build stamps can affect rebuilt hashes.

Run python audit.py here for the completed series. Inspect weak.json and early.json separately for the interrupted command and boot failure. collect.py accepts the serial port, installed image file, fresh JSON path and optional alternate. Verify flash independently before collection. It now waits for READY after reset. Earlier strict runs started after a fixed delay. No raw serial dump is retained.

Host checks from the staged src directory with Visual Studio 2022 and Python with pycrate 0.8.1

~~~bat
cl /std:c11 /Icomponents/lte_phy /Icomponents/lte_phy/include /Iapps/cell_scan/build/config scripts/test_cell_regs.c components/lte_phy/cell_regs.c /Fe:testregs.exe
testregs.exe
cl /std:c11 /Iapps/cell_scan/main apps/cell_scan/tests/match_pool_test.c /Fe:pool.exe
pool.exe
cl /std:c11 /LD apps/cell_scan/main/sib1.c /link /EXPORT:sib1_cell /OUT:parser.dll
python PATH_TO_SIB21/test_parser.py ./parser.dll
~~~

The field parser was tested on synthetic UPER messages only. There is no independent known full RF-to-SIB1 vector in this experiment. The independent PCFICH reference is in ../placa_cfi/overlay/apps/cell_scan/tests/cfi_reference.py.
