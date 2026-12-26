# Live Open5GS test with the ESP32-S3

[Protocol](PROTOCOL.md) / [UART events](live1.json) / [Core timestamps](core1.json) / [Hashes](SHA256SUMS)

ESP32-S3 runs the existing synthetic subscriber, NAS and lwIP. An isolated
Open5GS core receives registration messages and assigns IPv4. The local VM
UDP server receives the board's challenge and checks the acknowledgement
of its own fresh challenge. UART and software replace radio and the station.
No Wi-Fi, public operator, Monogoto profile or Internet data path.

| Reset | Scenario | Full case ms | Observation |
|---|---|---:|---|
| 1 | ok | 1572.1 | server confirmed A |
| 2 | ok | 1374.6 | server confirmed A |
| 3 | ok | 1379.4 | server confirmed A |
| 4 | silent | 4370.1 | one ICMP, no UDP, explicit TIMEOUT, no A |
| 5 | wrong | 1392.7 | incorrect challenge rejected, no A |

Sol D: functional PASS 5/5. Ten blocked DATA commands outside registration.
The live VM also recorded five Attach complete messages in MME and five
IPv4 entries in SMF since boot. Aggregate logs omit payloads and cannot
independently reproduce checksums. Times cover the entire test, not RTT.
The silent case tests an explicit transport timeout, not autonomous expiry.
The bearer is range checked, not compared to a separately read E-RAB ID.
Mutable SIM state lives in RAM. The two public test constants from the
original synthetic fixture are compiled into the local test app. A strict
RAM-only profile requirement is not met. Never substitute operator keys.

## Reproduction

- Build ESP-IDF 5.5.3 target esp32s3 with an external short build directory.
  Local BIN SHA256 3ca3e88d437e25ad7348f0bbae2708eed08e88f313f3913db443f2a42bcba05b.
  ELF SHA256 399ce34bfd367635e9a8d3abce221cd02c8ae7595cb711b1f2669949f22eeefb.
  Verify the app partition before and after loading at 115200 baud.
- Use the existing synthetic 001/01 Open5GS lab in a temporary QEMU snapshot
  with restrict=on, SSH forwarded only to 127.0.0.1:2222. Place station.py,
  ../pruebas/red.py and ../placa_ip/peer.py together in /tmp/live.
- Run bridge.py COM4 new.json -- followed by local lab SSH arguments and
  the single remote command 'cd /tmp/live && python3 -u station.py'.
  Do not log the control channel. Shut down the snapshot after collecting
  only aggregate timing data. No subscriber data is needed in the results.
