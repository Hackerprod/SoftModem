/* SPDX-License-Identifier: AGPL-3.0-or-later */
#pragma once
#include <math.h>
#include <stdint.h>

typedef struct { int ok; float hz, quality; } cp_estimate;

/* Interpolate 16 MHz receiver samples on the decoder 15.36 MHz grid.
 * Bounds for both endpoints are checked once by the caller. */
static inline void cp_point(const uint32_t *words, int p, float *i, float *q)
{
    int pos = p * 25, base = pos / 24;
    float a = (pos % 24) / 24.0f;
    int x = esp_sdr_rx_i(words[base]), y = esp_sdr_rx_q(words[base]);
    *i = x + a * (esp_sdr_rx_i(words[base + 1]) - x);
    *q = y + a * (esp_sdr_rx_q(words[base + 1]) - y);
}

/* Measure the four symbol prefixes in the second slot without peak search.
 * The prefix is broadband. It is not a cell-specific frequency reference.
 * Center each symbol to reject DC. The phase gives CFO modulo 15 kHz. */
static cp_estimate measure_cp(const uint32_t *words, int n, int start)
{
    cp_estimate out = {0, NAN, 0};
    if (!words || start < 0 || start > 640 ||
        (start + 10976 + 71 + 1024) * 25 / 24 + 1 >= n) return out;
    float re=0, im=0, ex=0, ey=0;
    int p=start+7680;
    for (int s=0; s<4; ++s) {
        int len=s ? 72 : 80;
        float sx=0, sy=0, su=0, sv=0;
        for (int j=0; j<len; ++j) {
            float x,y,u,v;
            cp_point(words,p+j,&x,&y);
            cp_point(words,p+j+1024,&u,&v);
            sx+=x; sy+=y; su+=u; sv+=v;
            re+=x*u+y*v; im+=y*u-x*v;
            ex+=x*x+y*y; ey+=u*u+v*v;
        }
        re-=(sx*su+sy*sv)/len; im-=(sy*su-sx*sv)/len;
        ex-=(sx*sx+sy*sy)/len; ey-=(su*su+sv*sv)/len;
        p+=len+1024;
    }
    if (!(ex>0 && ey>0 && re*re+im*im>0)) return out;
    out.quality=fminf(1.0f,(re*re+im*im)/(ex*ey));
    out.hz=-atan2f(im,re)*(15000.0f/6.28318530718f);
    /* Use the existing CP power gate for experimental correction only. */
    out.ok=isfinite(out.hz) && out.quality>0.36f;
    return out;
}
