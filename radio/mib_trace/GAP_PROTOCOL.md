# Public SIB1 transport diagnostic

Astra A / Sol B / Luna C / Sol D. Compare two consecutive series of nine resets and at most twelve opportunities each. Same full_hyper regular receiver, only counters added. Check RX_ONLY, linked radio entries and backup before application swap. No private traffic, retained payload, transmitter or registration. Preserve failed trials and separate any pilots. No replacement of losses.

Primary: ordinary grants must partition into pre-turbo errors, turbo initialization failures, accepted by iteration 1..4 and exhausted blocks. Count uniform tentative outputs separately since they do not reach CRC. Verify each accepted block against UPER. Track missing bits separately from partial symbols, quantized zeros, clipped and nonfinite values. Compare LLR proportions within resets containing both classes. Report all sessions including abstention. Do not claim causality or treat a grant as independent ground truth. No parameter tuning.

## Additional paired test (gap8 only)

Two further independent series of 9 x 12. After four failed calls on each block continue to eight only on this public SI path, unchanged LLRs, state, uniform rejection and CRC. Each call runs one constituent decoder. Count first accepted call, clipping per block and UPER validation by early/late class. Require rescues with full UPER in at least two restarts per series and zero accounting inconsistencies. Report capture loss and session durations. No replacements, no deployment decision.
