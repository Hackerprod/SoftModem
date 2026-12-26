/* Compare interpreted SIB1 fields without depending on struct padding. */
static bool same_fields(const struct sib1_info *a, const struct sib1_info *b)
{
    if (!a || !b || a->nplmn < 1 || a->nplmn > 6 ||
        b->nplmn < 1 || b->nplmn > 6) return false;
    if (a->nplmn != b->nplmn || a->band != b->band ||
        a->tac != b->tac || a->cell_id != b->cell_id ||
        a->barred != b->barred || a->tdd != b->tdd) return false;
    for (int i = 0; i < a->nplmn; i++) {
        if (a->plmn[i].mcc != b->plmn[i].mcc ||
            a->plmn[i].mnc != b->plmn[i].mnc ||
            a->plmn[i].mnc_digits != b->plmn[i].mnc_digits) return false;
    }
    return true;
}
