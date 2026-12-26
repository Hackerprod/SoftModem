/* Compare one decoded hyper field and the remaining SIB bits without logging values. */
static int hyper_counts[10];

/* Count pair outcomes; categories 6-9 are additional delta checks for valid pairs. */
static void compare_hyper(const struct sib_stream *a,const struct sib_stream *b,int turns)
{
    bool a_present, b_present, hyper_same, rest_same;

    if (!a || !b || !a->data || !b->data || a->pos < 0 || b->pos < 0) {
        hyper_counts[1]++;
        return;
    }

    if (a->hyper_count == 0 && b->hyper_count == 0) {
        hyper_counts[0]++;
        return;
    }

    a_present = a->hyper_count == 1;
    b_present = b->hyper_count == 1;
    if (!a_present || !b_present || a->hyper_pos != b->hyper_pos ||
        a->hyper_pos < 0 || a->hyper_pos > a->pos - 10 ||
        b->hyper_pos < 0 || b->hyper_pos > b->pos - 10 ||
        a->hyper_value < 0 || a->hyper_value > 1023 ||
        b->hyper_value < 0 || b->hyper_value > 1023) {
        hyper_counts[1]++;
        return;
    }

    hyper_same = a->hyper_value == b->hyper_value;
    rest_same = a->pos == b->pos &&
        equal_span(a->data, 0, b->data, 0, a->hyper_pos) &&
        equal_span(a->data, a->hyper_pos + 10, b->data, b->hyper_pos + 10,
            a->pos - a->hyper_pos - 10);

    if (rest_same && hyper_same) hyper_counts[2]++;
    else if (rest_same) hyper_counts[3]++;
    else if (hyper_same) hyper_counts[4]++;
    else hyper_counts[5]++;

    if (turns > 0) {
        int delta = (b->hyper_value - a->hyper_value + 1024) % 1024;
        if (delta == turns % 1024) hyper_counts[6]++;
        else hyper_counts[7]++;
    } else if (turns == 0) {
        if (hyper_same) hyper_counts[8]++;
        else hyper_counts[9]++;
    }
}
