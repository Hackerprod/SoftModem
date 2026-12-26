# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reverse timing order and distinguish byte and field equality in volatile memory."""
from make_grid_si import cp_app, cp_phy, base, once, include

def reverse(source):
    s=cp_app(source)
    s=once(s,"static void cp_compare(", include("same_fields.inc")+include("compare_bytes.inc")+"\nstatic void cp_compare(")
    s=once(s,"int order[2] = {(slot - 1) % 2, 1 - ((slot - 1) % 2)};", """struct observed_block other = {0};
    int order[2] = {slot % 2, 1 - slot % 2};""")
    s=once(s,"int parity = (slot - 1) % 2;", "discard(&other, sizeof(other));\n    int parity = slot % 2;")
    s=once(s,"if (success[branch][2]) remember_parse(branch, len, buf);", """if (success[branch][2]) {
                remember_parse(branch, len, buf);
                check_data(1, &other, buf, len, &info);
                if (branch) check_data(0, &ref_cp, buf, len, &info);
            }""")
    return once(s, "    cp_report();", "    compare_report();\n    cp_report();")

if __name__=='__main__':
    base.generate_app,base.generate_decoder=reverse,cp_phy
    base.main()
