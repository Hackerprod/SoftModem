# Shared LTE broadcast acquisition on ESP32-S3

See [protocol](PROTOCOL.md) and [results](RESULTADOS.md). This receiver is limited to public broadcast information. It has no network registration or SIM function. It records numeric counters only. The acquisition buffers are volatile.

## Code origin

The build uses the [pinned NoModem scanner](https://github.com/jonathanmuller/NoModem/tree/961c3ac1c07193c6ed492eb3cc1704ffa9005651/apps/cell_scan) and the [sib21 overlay](../sib21/README.md), including AGPL-3.0-or-later and the [third-party notices](../sib21/licenses). The paired program embeds two selectors in one firmware. It does not compare the historical binaries as black boxes.

- A uses the sib21 stack16 provisional match pool. Both selectors use a common 12-phase cadence across six rounds.
- B incorporates the normalized SSS detector from the prepared MicroCore RX source, first direct SF0 or validated SF5 pairs from pair.inc, anchor.h and consensus.h. This adaptation projects the clock on each opportunity and uses internal memory for the consensus fit. It does not import the complete long-duration tracking loop.
- Both share the NoModem broadcast decoder. The dual experiment additionally ports the timing and residual CFO of rx_scan.inc branch 2. Its timing differs from the control in more than one parameter. Results cannot isolate a single cause.
- The linked PHY library powers the receive circuitry. The SDR transmit and DAC entry points and network join functions were checked in the ELF. This is a software check, not a physical emissions test.

## Reproduction

With ESP-IDF 5.5.3 active, run rebuild.ps1 with -Repo pointing to the pinned clone, a fresh short -Stage and -Variant paired, age or dual. The script builds only. The historical images are identified by SHA256SUMS. Use a compatible ESP32-S3 build configuration and verify the actual partition layout before any application-only installation. Do not replace the board partition table or bootloader.

The collection scripts expect a verified image on the board, a serial port at 115200 baud, an image path and a fresh result filename. Each reset must produce READY. The stored image hash identifies the local input file. It does not independently attest the device. The original trials used a separate flash verification.

From this directory with Python and pyserial installed

~~~powershell
python -B audit.py results.json paired.bin
python -B audit_followups.py
~~~

From a Visual Studio 2022 developer console, test the anchor and consensus logic without the board

~~~bat
cl /std:c11 /Itests /Imain tests/test_clock.c /Fe:clock.exe
clock.exe
~~~

The host allocator mock is outside the firmware include paths. The tests cover a synthetic clock, the 72-entry bound, held-out disagreement, different cells, the frequency boundary and allocation failure. They do not test radio reception.
