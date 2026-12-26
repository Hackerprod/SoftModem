# Capture scheduling

One RX-only firmware. Same MIB, rate probe, CP, CFO, grid and lead time, eight turbo calls, joint masks and SF6 negative control. Nine restarts per series. Twelve potential attempts per restart. No retries or substitution of exclusions.

First compare the fast input and the ordinary path on the same samples, fast first to test without state left by the current probes. Restore CFO and accounting. Compare both full votes, outputs and control masks, grant CFI and decoded bytes in RAM. Not independent PHY states. Require >=50 pairs, >=1 UPER, positive SF5 and empty SF6, zero mismatches, fallbacks or errors. If this passes run two fresh alternating series. A starts original, B starts fast. No credit for steps skipped in the double-work check.

Primary: sum(skips)/sum(links), excluding the first index per reset. Require >=20% reduction and favorable median in each series, >=3 complete SI sweeps per arm and series and at least one UPER per arm and series. Require no grid reversals, capture losses, timing misses, errors or SF6 positives. A reset without SI is retained separately. Fast mode does not measure the redundant PSS/CRS diagnostics. Retain all actual acquisition and SI gates. Report actual projected intervals, wait plus acquisition, CP, PSS, CRS and inspection cycle counts. No claim about RF quality or registration.
