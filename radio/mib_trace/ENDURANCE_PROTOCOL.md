# Long physical public SI reception and per-slot pilot quality

Astra A proposed, Sol B validated before acquisition. Only run following
selection of the intended steady receiver and its independent continuous
HOLD pass. No lowering of the quality or timing requirements. Diagnostic
transport before scaling: four resets 2323 inv0000, eight calibration
slots + 96 evaluations in each, with every HOLD condition and all
transport checks passing on all four before the longer series.
No reset is replaced. Report all incomplete schedules.

Long series: four new resets 2323 inv0000. Eight calibration positions
then 1,504 evaluations. Retain all measurements, including skipped slots.
Require all 1,512 inspections and effective compact coverage in both SFs,
each 1,503 consecutive intervals of exactly two grid steps with positive
measured dt, total dt after calibration >60 s by the receiver clock,
all 188 disjoint 8-slot blocks with at least one strict acceptance, and
longest consecutive run of misses <=8 including both edges, for every
reset. Report separate 7 startup intervals, transition, min/max and sum,
750+1 causal updates, 752 pairs, 1,497 sliding windows, partial grants,
clock and loss. Report quarter summaries of 376 observations, median
paired differences for D0/D1/T01 using trusted assignments, independent
of decoding result. Controls from PROBE, REUSE, SMOOTH and HOLD remain
in force. Only one B decision drives every corrected decode. The first
36 diagnostic window entries do not cover an entire trial.

## E1 observation and link

Maintain an absolute index for scheduling, phase, parity, elapsed time,
SFN wrapping and 8-slot causal history. Storage index only uses modulo 16
for every PH, JOIN, QUAL, ANCH and SMT access. Clear a reused slot before
setting its arm. A missing slot still exists. A pending row must not be
silently overwritten. Clear only bounded memory at exit. Widen cumulative
GRID, BATCH and SCHED cycle totals to uint64, use local wrap-safe uint32
differences, and retain full precision of time deltas and signed margin.
Do not reset the original tracking, control or combination logic.
No radio transmission or credentials. No raw signals, messages, subscriber
identities, cell identities or absolute timestamps in telemetry.

Each E1 record on UART0 is exactly 116 bytes: ASCII E1 followed by a space,
112 canonical base64 characters and one LF. Binary layout is little endian
`<BHBibbqhqB13hhBh10HI`, 84 bytes. Serialize each field without native
padding, check ranges and report a fault rather than silently narrowing.

1. Version byte 1, global index u16, PH flags u8 bits 0..7 in order
   arm, ok, work, lock, grant, crc, uper, veto.
2. PH step i32, phase and rv i8, offset i64, cp i16, dt i64.
3. Flags u8 bits 0..4 mix, used, trust, accepted, ANCH.b. Upper 3 zero.
4. QUAL 13 signed i16 in order rb nr cfi k n0 n1 d0 d1 f01 f23 t01 angle invalid.
5. ANCH hz i16, n u8, delta i16, n and delta zero during calibration.
6. SMT 10 u16 in order b applied err n0 n1 d0 d1 t01 interior zero.
7. CRC32 IEEE on the preceding 80 bytes as u32, matching zlib.crc32.

Write a previous full record only when FIFO fits, immediately following
the next capture even on failure, without blocking a measurement.
Retry pending rows before reusing their storage, count deferrals and
fail on loss. Drain the tail after every sweep before other reporting.
Retain only complete E1 records and declared telemetry, no console
transcript. Verify index, CRC, byte count, stream checksum, reconstructed
fields and original independent aggregates. Timed-out, garbled or
missing rows invalidate evidence separately from radio failures.
