# SPDX-License-Identifier: AGPL-3.0-or-later
"""Match each public-channel hypothesis to exactly one firmware call."""
from pathlib import Path
import make_broadcast as base
original_app, original_phy = base.generate_app, base.generate_decoder
once = base.replace_once

def pair_app(source):
    app = original_app(source)
    header = Path(__file__).with_name("paired_si.inc").read_text(encoding="ascii")
    app = once(app, "static void read_si(", header + "\nstatic void read_si(")
    for i, start in enumerate(("start", "cp")):
        app = once(app, f"esp_sdr_si_from_capture(words, burst_n, {start}, 5, payload, sizeof(payload))",
                   f"paired_si(words, {start}, payload, sizeof(payload), {i})")
    # Emit aggregate bins after the last capture.
    report = r'''    printf("PAIR first=%d equal=%d different=%d", first_payload, equal_payload, different_payload);
    for (int r = 0; r < 2; ++r) {
        for (int step = 0; step < 4; ++step) {
            for (int i = 0; i < 6; ++i) printf(" p%d%d%d=%d", r, step, i, paired[r][step][i]);
            for (int i = 0; i < 4; ++i) printf(" c%d%d%d=%d", r, step, i, chosen[r][step][i]);
        }
    }
    putchar('\n');
    clear_pair();
'''
    return once(app, '    printf("SI ', report + '    printf("SI ')

def pair_phy(source):
    phy = original_phy(source)
    phy = once(phy, "unsigned public_grants;", "unsigned public_grants;\nint si_used_cfi;")
    phy = once(phy, "const uint16_t rnti = 0xffff;", "si_used_cfi = 0;\n\tconst uint16_t rnti = 0xffff;")
    return once(phy, "public_grants++;", "public_grants++;\n\tsi_used_cfi = cfi;")

if __name__ == "__main__":
    base.generate_app, base.generate_decoder = pair_app, pair_phy
    base.main()
