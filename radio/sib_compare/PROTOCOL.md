# Paired public broadcast protocol

Freeze the schedule before starting. Use one temporary app on the same ESP32-S3 and reset before every pair. Alternate the two settings previously tested. The receiver remains passive, without SIM, network registration or user traffic decoding. Only numeric aggregate results are saved.

| Pair | Offset in kHz | Post-selection order |
| --- | --- | --- |
| 1 | 0 | AB |
| 2 | +40 | BA |
| 3 | 0 | BA |
| 4 | +40 | AB |
| 5 | 0 | AB |
| 6 | +40 | BA |

A uses the sib21 stack16 selector, including provisional weak matches. B uses the normalized MicroCore selector and the first direct SF0 or validated SF5 anchors with the previous clock prior and consensus fallback. Both use the same 72 scheduled bursts per pair, six rounds of twelve phases. The shared cadence is a deliberate change from the historical A schedule. This compares adapted selectors, not full firmware images. Later captures are successive and may be affected by order, elapsed time and channel variation. The order is balanced overall only.

Record every failure. Count selected references separately from independent sampling-rate checks, PBCH opportunities, valid CRCs and coherent double MIB. The MIB gate for further testing requires the independent probe and a supported four-port cell with 50 PRB. Keep six MIB opportunities maximum and six SF5 opportunities maximum per arm. Use the existing CFI coherence, timing, wrong-subframe and word checks. Diagnostic upstream scores do not confirm CFI. Count SI grants, CRC and parsed SIB1 prefixes separately. Success requires a strict valid CFI and a parsed SIB1 with valid CRC, reporting co-occurrence separately. Do not infer connectivity or change thresholds based on outcomes. Missing opportunities are not decoding failures.
## Supplemental timing comparison

Four independent pairs in this order, BI then BD at nominal, BD then BI at +40 kHz, BD then BI at nominal, BI then BD at +40 kHz. Each command resets the board. BI ends at the first direct SF0. BD freezes it while finishing the 72-burst scan. If there is no direct selection the same SF5 fallback applies to both. Record the actual number of bursts, selected references, probe ages and first PBCH opportunity age. These are separate acquisitions and cannot isolate the effect of timing alone.
## Supplemental PBCH comparison

Use B with immediate SF0 and four independent commands alternating nominal and +40 kHz. For each selected reference, compare six shared PBCH opportunities with successive alternating orders. Timing of the scheduled burst includes the sample clock projection exactly once. Compare the historical MicroCore branch 2 method of refining the start against NoModem on identical words. These methods differ in CP search width, timing origin and CFO handling. Separate the outcomes, without choosing individual successful captures. Keep separate MIB histories. Forward only one supported, confirmed outcome with a positive secondary probe to the public SI decoder. Prefer MC on ties. SI results cannot be compared between methods under this rule.

## Replication rule

The first four dual commands produced two individual MC CRC hits across two different sessions. Replicate the identical four-command sequence twice with the verified dual.bin image. Keep both sets separate and complete regardless of outcomes. Do not combine single confirmations across resets. Each eligible session has six paired PBCH opportunities.
## Extended MC only

After completing both replications, use four BI sessions alternating nominal and +40 kHz. Remove the competing NM timing path from PBCH. Keep the NoModem broadcast decoder, 24 scheduled MC opportunities per selected reference, independent ordinal masks and six SF5 opportunities at most. Select the latest supported coherent pair only. Interpret this as a separate series, since both processing load and number of opportunities change. Do not combine sessions.
