# Research checkpoint — 2026-12-26 UTC

This is a snapshot of the SoftModem research sources, test programs, build instructions, and written experimental results. The original working directory and device firmware were not changed.

The objective remains an authorized bidirectional cellular connection using the ESP32-S3. A successful offline or UART/Open5GS test is not evidence of a physical radio data connection. The current radio investigation is passive reception: sustained SIB1 decoding remains unresolved. The latest reported paired reception results are 89/192 (phase 0/4) and 94/192 (phase 2/6); nominal 40 ms cadence was maintained in 380/380 intervals. A regular reception run of 1.88 s was observed in 4/8 sessions. These are reported research observations, not independent validation of this backup.

This public checkpoint intentionally excludes raw captures, experimental binaries, build caches, imported repository copies, local credential/profile files, and other working data. Test fixtures and documented public test vectors remain. The deployed service hostname has been replaced with a placeholder in the exported source/docs; local user paths in prose are generalized; a private, unsent commercial correspondence draft was omitted while retaining the technical verification protocol. Nested SHA256SUMS files are historical experiment records; only SOURCE-SHA256SUMS describes this sanitized source export. Some tests require local captures, matching pinned upstream source, or lab equipment and are not claimed to run standalone from this snapshot. No real-world operator registration or Internet data session is claimed.

Source notices and third-party license files are retained as found; copies of the existing AGPL and GPL texts are in LICENSES/. Consult the per-file notices and provenance documents for the corresponding upstream sources.

No transmissions, firmware uploads, or active tests were performed while creating this checkpoint.
