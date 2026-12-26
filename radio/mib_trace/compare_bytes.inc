/* Reference bytes never leave the receiver. Compare only after CRC and parse. */
struct observed_block {
    int n;
    uint8_t data[128];
};
static struct observed_block ref_cp, second_cp;
static int comparisons[2][4], new_content, later, repeated;

static bool identical(const struct observed_block *ref, const uint8_t *data, int n)
{
    return ref->n == n && !memcmp(ref->data, data, n);
}

/* One record per comparison, and one additional reference per CP session. */
static void check_data(int cross, struct observed_block *ref, const uint8_t *data,
                       int n, const struct sib1_info *now)
{
    if (n <= 0 || n > (int)sizeof(ref->data)) return;
    if (!ref->n) {
        memcpy(ref->data, data, n);
        ref->n = n;
        return;
    }
    struct sib1_info old = {0};
    int *row = comparisons[cross];
    row[0]++;
    row[1] += ref->n == n;
    bool same = identical(ref, data, n);
    row[2] += same;
    row[3] += !sib1_cell(ref->data, ref->n, &old) && same_fields(&old, now);
    discard(&old, sizeof(old));
    if (cross) return;
    if (second_cp.n) {
        later++;
        repeated += identical(&second_cp, data, n);
    } else if (!same) {
        new_content++;
        memcpy(second_cp.data, data, n);
        second_cp.n = n;
    }
}

static void compare_report(void)
{
    printf("CMP second=%d later=%d repeated=%d", new_content, later, repeated);
    for (int a=0; a<2; a++)
        for (int b=0; b<4; b++) printf(" d%d%d=%d",a,b,comparisons[a][b]);
    putchar('\n');
    discard(&ref_cp, sizeof(ref_cp));
    discard(&second_cp, sizeof(second_cp));
    discard(comparisons, sizeof(comparisons));
    new_content = later = repeated = 0;
}
