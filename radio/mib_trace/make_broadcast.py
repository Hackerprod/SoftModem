# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compose the temporary MIB drift and public SI diagnostics receiver."""
import argparse
from pathlib import Path
from tempfile import NamedTemporaryFile

import make_dcprobe


# Preserve the original PSS, CRS and public SI controls.
dual = (Path(__file__).resolve().parent.parent / "sib_compare/dual_main.c").read_text()
def section(start,end):
    left=dual.index(start)
    return dual[left:dual.index(end,left)]

stats=section("struct pss_path {","    int strong, weak, direct") + "    int support50, support4, si_pairs, si_cap;\n"
stats=stats.replace("    int bursts, errors, pss;", "").replace("    int probes, passes, tries, crc, valid, confirmed, supported, precise, mib_retry;", "").replace("int captures, synced", "int synced")
helpers=section("static int pss_start(", "static void discard(") + section("static void read_si(", "/* Use the measured MIB")
follow = "static void read_cfi(" + dual.split("static void read_cfi(",1)[1].split("\n}",1)[0] + "\n}\n"
# Both timestamps share the same delay. Use the measured period for the entire projection.
follow=follow.replace("int pci)", "int pci, double period)").replace("frame + (sfn & 1) * frame_cycles + 5 * ms", "frame + llround(((sfn & 1) + 0.5) * period)")
follow=follow.replace("s->ppb, NULL)", "(int)llround((period / frame_cycles - 1.0) * 1e9), 0, NULL)").replace(" - rx_bias;", ";").replace("s->captures++", "s->si_cap++")
follow=follow.replace("i < attempts", "i < 12").replace("struct esp_sdr_rx_burst b;", "s->si_pairs++;\n        struct esp_sdr_rx_burst b;")
follow=follow.replace("        fallback_cfo = esp_sdr_dl_get_cfo();", "")
SI_CODE = "enum { cp_span = 400 };\nstatic struct esp_sdr_mib si_mib;\nstatic float si_mib_cfo;\nstatic bool si_mib_ready;\n" + helpers + follow
FIELDS = """path.locked path.aligned path.nominal path.strong path.identified path.same path.sf5 path.residual path.compatible path.synced path.histogram[1] path.histogram[2] path.histogram[3] path.controls
support50 support4 regs si_pairs si_cap timing_ok sync_error sf5 coh_ok cp_ok nominal_ok cfo_ok synced controls histogram[1] histogram[2] histogram[3] invalid observed wrong upstream[1] upstream[2] upstream[3] si_attempts si_retry si_errors grants si_crc sib1 sib1_with_cfi""".split()
def key(f):
    return f.replace("path.","p_").replace("histogram","cfi").replace("[","").replace("]","")
def report():
    return '    printf("SI ' + " ".join(key(f)+"=%d" for f in FIELDS) + '\\n",\n           ' + ", ".join("s->"+f for f in FIELDS) + ");\n"

def replace_once(source, anchor, replacement):
    """Reject source drift before generating staged output."""
    if source.count(anchor) != 1:
        raise ValueError(f"Unexpected source layout at {anchor!r}")
    return source.replace(anchor, replacement)


def generate_app(source):
    """Apply DC probe generation, then add one gated public SI follow-up."""
    source = make_dcprobe.generate(source)
    if source.count("slots_per_arm = 366") != 1:
        raise ValueError("Unexpected MIB sweep limit")
    source = source.replace("slots_per_arm = 366", "slots_per_arm = 24")

    source = replace_once(source, "struct stats {", stats)
    source = replace_once(source, "struct trace {\n", SI_CODE + "struct trace {\n")
    branch_anchor = """                r->confirmed |= bit;
                if (!h->confirmed) s->confirmed++;
                h->confirmed = 1;
                break;"""
    branch_change = """                r->confirmed |= bit;
                if (!h->confirmed) s->confirmed++;
                h->confirmed = 1;
                if (branch == 3 && r->arm == 1) {
                    si_mib = current.mib;
                    si_mib_cfo = cfo;
                    s->support50 = current.mib.nprb == 50;
                    s->support4 = current.mib.ports == 4;
                    si_mib_ready = true;
                }
                break;"""
    source = replace_once(source, branch_anchor, branch_change)

    source = replace_once(source,
        """    struct references refs[2] = {0};
    struct drift_state drift[2] = {0};""",
        """    discard(&si_mib, sizeof(si_mib));
    si_mib_ready = false;
    struct references refs[2] = {0};
    struct drift_state drift[2] = {0};
    bool si_done = false;
    bool stop_mib_after_si = false;""")

    diag_anchor = """            diagnose(s, &r, b.words, slot / 2, residual, t, &refs[arm], g->pci, &drift[arm]);
        }
        report_slot(slot / 2, &r);"""
    diag_change = """            diagnose(s, &r, b.words, slot / 2, residual, t, &refs[arm], g->pci, &drift[arm]);
            if (arm == 1 && !si_done && s->passes > 0 &&
                (r.confirmed & (1U << 3)) && si_mib_ready &&
                r.pred >= 0 && r.pred <= 640) {
                double period_now = median_period(&refs[arm]);
                if (s->support50 && s->support4 && isfinite(period_now) && period_now > 0) {
                    /* Project the decoder grid onto CPU cycles once. */
                    uint64_t reference = t + (uint64_t)llround((double)r.pred / 0.064);
                    esp_sdr_dl_set_cfo(si_mib_cfo);
                    esp_sdr_dl_set_ports(si_mib.ports);
                    s->regs = esp_sdr_cell_regs_build(g->pci, si_mib.phich_res,
                                                      si_mib.phich_ext, si_mib.ports) == 0;
                    if (s->regs) read_cfi(s, reference, si_mib.sfn, g->pci, period_now);
                    else failure(s, -EINVAL);
                    esp_sdr_dl_set_ports(2);
                    si_done = true;
                    stop_mib_after_si = true;
                }
            }
        }
        report_slot(slot / 2, &r);
        if (stop_mib_after_si) break;"""
    source = replace_once(source, diag_anchor, diag_change)

    source = replace_once(source, '    printf("MIB scheduled=', report() + '    printf("MIB scheduled=')
    source = replace_once(source, "    report(s);", """    report(s);
    discard(&si_mib, sizeof(si_mib));
    si_mib_ready = false;
    si_mib_cfo = 0;""")
    return source


def generate_decoder(source):
    """Apply the synchronous DC mean compensation to an instrumented PHY copy."""
    return make_dcprobe.decoder(source)


def main():
    """Replace only matching temporary app and PHY files after full validation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("phy", type=Path)
    args = parser.parse_args()
    app, phy = args.app.resolve(), args.phy.resolve()
    if (args.app.is_symlink() or args.phy.is_symlink() or app == phy or
            app.name != "app_main.c" or phy.name != "dl_rar.c" or app.parent == phy.parent):
        parser.error("Expected separate temporary app_main.c and dl_rar.c paths")
    app_text = generate_app(app.read_text(encoding="ascii"))
    raw_phy = phy.read_bytes()
    phy_text = generate_decoder(raw_phy.decode("utf8").replace("\r\n", "\n"))
    if b"\r\n" in raw_phy:
        phy_text = phy_text.replace("\n", "\r\n")
    outputs = ((app, app_text.encode("ascii")), (phy, phy_text.encode("utf8")))
    pending = []
    try:
        for path, content in outputs:
            with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
                pending.append((Path(tmp.name), path))
                tmp.write(content)
        for tmp, path in pending:
            tmp.replace(path)
    finally:
        for tmp, _ in pending:
            tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    main()

