# ESP32-S3 processing budget

[Plan](MARGIN_PROTOCOL.md) / [first image](margin.json) / [second image](margin2.json)

Three initial attempts failed with -42 (pss_init needs two 24576-byte
aligned buffers). The new timing array occupied 2016 bytes of static RAM.
Moving that reservation after receiver setup allowed all three attempts to
complete. Allocation order matters here. No single largest-block value
was measured at failure, so fragmentation is not proved. The second image
reported 28320 free internal bytes and 7680 largest at startup, with no
allocation errors. Both images passed the RX-only check and were verified
on the device. The detector and RF configuration were unchanged.

| Reset | Received | Adjacent intervals | Above 40 ms | Min fixed margin ms | Valid SIB1 |
|---|---:|---:|---:|---:|---:|
| 1 | 12/12 | 11 | 0 | 3.737 | 6 |
| 2 | 12/12 | 11 | 0 | 3.402 | 0 |
| 3 | 12/12 | 11 | 0 | 3.056 | 0 |

| Quantity, ms | Min | Median | Max |
|---|---:|---:|---:|
| RX timestamp to return | 1.033 | 1.034 | 1.035 |
| Return to next dispatch | 23.149 | 32.852 | 33.928 |
| Dispatch to next RX timestamp | 5.037 | 6.115 | 15.816 |
| Fixed grid margin | 3.056 | 4.134 | 13.836 |
| Measured interval | 39.999771 | 39.999883 | 40.000000 |

Run python -B margin_host.py margin2.json for validation. The 33 intervals
all closed exactly in cycle counts. The gap includes preparation and waiting.
These extrema are not guaranteed deadlines. The earlier DUAL check had
less margin. Only 1/3 resets produced valid SIB1. No operator session or
uplink was tested.
