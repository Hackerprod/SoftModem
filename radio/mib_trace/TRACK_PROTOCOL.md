# Active tracking comparison on the passive receiver

This is a new trial. Unlike the diagnostic SSS comparison, both decisions drive their own MIB tracking. No TX, operator access, subscriber data, identifiers or raw samples. Preserve the original acquisition, timing grid, PBCH decoder, frequency correction and coherence rules. Each received burst supplies one peak to both weightings at the same phase and refined frequency. The original SSS decision and acquisition-style normalization share the thresholds 0.4 and 1.8 times the next score, and must match the selected group, frame half and layout. No fallback or frequency calibration.

## Protocol recorded before collection

Two six-reset batches using the alternating settings of collect_probe. One additional six-reset batch only if fewer than two strict acquisitions overall in the first two. Never replace failures. Separate strict and provisional selections. Count 24 scheduled slots including missing references per selected reset. Report all resets. Bits 0/1 are direct original/normalized. Bits 2/3 are original/normalized causal predictions from at least two previous accepted boundaries, including when the current reference is absent. Use independent reference and MIB histories, shared current peak only. Confirmation requires a compatible earlier valid reading, including the correct frame advance. A closing confirmation must occur on slot 24.

Primary outcome is a strict session with at least one confirmed projected MIB. Report paired wins, ties and losses. To claim a repeated improvement require in each primary batch more normalized than original sessions with projected confirmation, more confirmed projection slots, and no reduction of closing confirmations. A batch without strict sessions cannot pass. Also report direct results, SSS coverage, eligibility, same-slot outcomes, missing data, frame gaps and longest runs without confirmation. A single closing observation cannot establish continuous or long-duration service.

## Acquisition controls

The initial batches and the prescribed repeat had no selections. Check three resets each at the two legacy settings from contraste_sf5, interleaved in a separate exploratory log. If neither yields any selection, run the previous verified sss.bin for two resets using the original two settings. Do not substitute these trials into the primary result or treat different times as the same physical input.

A provisional selection occurred in the alternative trial. The no-selection condition for reflashing the old diagnostic image did not occur. Check one additional exploratory batch at the two historical placa_rx settings, alternating three times each. Retain separate denominators. Reconstruct timing on the earlier diagnostic logs separately from present measurements.

Exploratory amendment before further measurement. No selection on the primary profile across 18 fresh resets. The only provisional selection on another setting allowed no decoding. Test the previous verified sss.bin once on each primary setting to check whether acquisition loss is also visible there. Report separately, never as a simultaneous control or proof of cause.
