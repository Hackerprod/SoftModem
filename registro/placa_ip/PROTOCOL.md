# ESP32-S3 IP bench

Astra A / Sol B, before measurements

- Scope: ESP-IDF 5.5.3, board UART0 at 115200, no RF. The PC terminates
  synthetic IPv4 locally and must not forward traffic. No provider profile.
- Reuse the existing synthetic NAS fixture. Report the nine NAS checks
  separately from the IP result. Only admit data after successful phase 5.
  Check that both directions are blocked before attachment and after
  detachment, with no pending frames.
- Run three consecutive hardware resets. Count every attempt. Require
  distinct challenges in each direction on each boot. No threshold changes.
- Wire format: TX or RX, space, one IPv4 datagram as hex, newline.
  UE 10.45.0.52:41000, test peer 192.0.2.1:42000. Verify IPv4 and UDP
  lengths, addresses, ports and checksums. Q + device nonce (16 bytes),
  R + device nonce + fresh peer nonce (16 bytes), A + both nonces.
- Before the valid reply inject three distinguishable invalid responses:
  damaged IP checksum, damaged UDP checksum, missing UDP checksum.
  Require the valid reply to be the only delivered datagram and its
  acknowledgement to match the fresh peer challenge.
- Pass only for all three boots. Report incomplete runs and debugging
  separately. No inference of LTE uplink, subscriber authentication,
  operator service or Internet connectivity from this bench.
