# ESP32-S3 / IPv4 over a lab UART

[Protocol](PROTOCOL.md) | [Manifest](SHA256SUMS) | [Original NAS fixture](../placa_nas/README.md)

The board runs the existing synthetic NAS transcript and opens an lwIP
interface after phase 5. Its UDP socket initiates the exchange and verifies
a new response. The PC generates IPv4 packets directly in memory. The
application removes the interface before local detach and checks its closed
state again afterwards. This tests adapter gates, not unsolicited network
detach. Only the small datagrams of this fixture are in scope.

| Dataset | Preceding esptool verification (baud) | Passed resets |
|---|---:|---:|
| results | 460800 | 2, 3 |
| repeat | none | 1, 2, 3 |
| after_verify | 460800 | 2, 3 |
| same_baud | 115200 | 1, 2, 3 |
| test-1 | 115200 | 1, 2, 3 |
| test-2 | 460800 | 2, 3 |
| test-3 | 460800 | 3 |
| test-4 | 115200 | 1, 2, 3 |

Original series fails the 3/3 requirement. All five failed attempts
exceeded the line buffer before the first recorded TX. No evidence of an
IP exchange on those resets. PC UART runs at 115200 in every case.
The later ABBA comparison has 6/6 at matching verification speed and
3/6 after faster verification. The underlying serial fault is unresolved.
No change to firmware, peer or line limit between sets.

Build with ESP-IDF 5.5.3 targeting esp32s3 in a short external build
directory with idf.py -B D:/SkynetScratch/ipbench -D IDF_TARGET=esp32s3 build.
On this specific board only the app at 0x10000 was temporarily replaced
after verifying its backup. Verify at 115200 before trial. From this folder
run python -B peer.py COM4 new_run.json in the IDF environment.
The measurements include deliberate 80 ms intervals between negative
controls. They cannot estimate radio RTT or carrier throughput.

No radio, live operator, real profile, IP forwarding or Internet path.
The next integration boundary is a live isolated core instead of replay.
