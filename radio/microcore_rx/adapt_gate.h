/* SPDX-License-Identifier: AGPL-3.0-or-later */
#pragma once
/* A strong competing identification always vetoes a weaker match. */
static inline int adapt_candidate(const struct sss_global_diag *gd, int pci, struct cs_ident *out)
{
    struct cs_ident id=gd->selected[1];
    if (id.sss.metric>0) {
        if (!gd->accepted[1] || id.pci!=pci || id.sss.layout!=CS_FDD_NORMAL || id.sss.sf!=0)
            return -1;
        *out=id;
        return 2;
    }
    id=gd->winner[1];
    if (id.pci==pci && id.sss.sf==0 && id.sss.layout==CS_FDD_NORMAL &&
        id.pss.metric>=CS_PSS_MIN && fabsf(id.pss.cfo_hz)<=50000 &&
        id.sss.metric>=CS_SSS_WEAK && id.sss.metric>=2*id.sss.second) {
        *out=id;
        return 1;
    }
    return 0;
}
