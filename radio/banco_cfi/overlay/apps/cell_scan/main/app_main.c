/* Synthetic temporal IQ bench for esp_sdr_cfi4; no SDR initialization or RF access. */
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <esp_sdr/dl_decode.h>
#include "esp_sdr/esp_sdr.h"
#include "cfi_iq_vectors.h"

struct sample_case { const uint32_t *words; int expected; };

static void run_case(const struct sample_case *test, int offset, unsigned index)
{
    static uint32_t shifted[ESP_SDR_SAMPLES_MAX];
    const int base = 600;
    const int start = base * 24 / 25 + offset;
    memset(shifted, 0, sizeof(shifted));
    int dest = base;
    for (int i = 0; i < 4096 && dest + i < ESP_SDR_SAMPLES_MAX; i++)
        shifted[dest + i] = test->words[i];
    struct cfi_pair result = {0};
    int rc = esp_sdr_cfi4(shifted, ESP_SDR_SAMPLES_MAX, start, &result);
    printf("CFILAB case=%u offset=%d expected=%d value=%d control=%d score=%.3f margin=%.3f control_score=%.3f rc=%d\n",
           index, offset, test->expected, result.value, result.control, result.score,
           result.margin, result.control_score, rc);
}

void app_main(void)
{
    const struct sample_case cases[] = {
        {iq_cfi1, 1}, {iq_cfi2, 2}, {iq_cfi3, 3},
        {iq_reserved, 0}, {iq_wrong_sf, 0}, {iq_noise, 0}
    };
    const int offsets[] = {0, 6, -6, 135, -135};
    esp_sdr_dl_set_pci(97);
    for (unsigned c = 0; c < sizeof(cases) / sizeof(cases[0]); c++)
        for (unsigned o = 0; o < sizeof(offsets) / sizeof(offsets[0]); o++)
            run_case(&cases[c], offsets[o], c);
}
