# Research export through STEP

[STEP](radio/mib_trace/STEP_RESULTS.md) adds a diagnostic reader and an independent timing audit for four physical restarts with the existing firmware. Both original [EARLY](radio/mib_trace/EARLY_RESULTS.md) controls remain excluded. Earlier results include the [LEAD study](radio/mib_trace/LEAD_RESULTS.md) and the [progress report](radio/mib_trace/PROGRESS-SEVEN.md).

The public checks run without device access. Replaying the physical series requires local records and a matching stage. Absolute workspace paths in new documents are represented by the PowerShell variable `$Stage`. Links to measurements withheld from the export are identified as local files. The local manifest names original artifacts. The [public source inventory](SOURCE-SHA256SUMS) lists the hashes of files in the export, excluding its own entry. The two manifests serve different purposes. The public export normalizes line endings and trailing blank lines in new files. A generator represents whitespace inside a template with explicit escape sequences. Python syntax trees are compared before and after formatting. The original experiment records keep the local file hashes.

Retained notices and [AGPL](LICENSES/AGPL-3.0.txt) and [GPL](LICENSES/GPL-3.0.txt) texts accompany the sources. See the [receiver provenance](radio/mib_trace/FOCAL_INTEGRITY.md), [srsRAN reference review](radio/mib_trace/PRISM_REFERENCE.md) and [SEVEN instrument record](radio/mib_trace/SEVEN_INTEGRITY.md) for details.

## Original export record

This is a snapshot of the SoftModem research sources, test programs, build instructions, and written experimental results. The original working directory and device firmware were not changed.

The objective remains an authorized bidirectional cellular connection using the ESP32-S3. A successful offline or UART/Open5GS test is not evidence of a physical radio data connection. The current radio investigation is passive reception: sustained SIB1 decoding remains unresolved. The latest reported paired reception results are 89/192 (phase 0/4) and 94/192 (phase 2/6); nominal 40 ms cadence was maintained in 380/380 intervals. A regular reception run of 1.88 s was observed in 4/8 sessions. These are reported research observations, not independent validation of this backup.

This public checkpoint intentionally excludes raw captures, experimental binaries, build caches, imported repository copies, local credential/profile files, and other working data. Test fixtures and documented public test vectors remain. The deployed service hostname has been replaced with a placeholder in the exported source/docs; local user paths in prose are generalized; a private, unsent commercial correspondence draft was omitted while retaining the technical verification protocol. Nested SHA256SUMS files are historical experiment records; only SOURCE-SHA256SUMS describes this sanitized source export. Some tests require local captures, matching pinned upstream source, or lab equipment and are not claimed to run standalone from this snapshot. No real-world operator registration or Internet data session is claimed.

Source notices and third-party license files are retained as found; copies of the existing AGPL and GPL texts are in LICENSES/. Consult the per-file notices and provenance documents for the corresponding upstream sources.

No transmissions, firmware uploads, or active tests were performed while creating this checkpoint.
