# Comparacion documental LTE

Barrido de 1842 a 2651 MHz. Fuera indica ausencia del punto solicitado.
Las frecuencias son ejemplos nominales. TDD comparte frecuencia. WINDOW suma lecturas activas.

| Banda | Sentido | MHz | Modo | PLL solicitado MHz | WINDOW | Centro PLL de perfil mas cercano del mismo modo (MHz) | Delta PLL MHz |
|---|---|---:|---|---:|---:|---:|---:|
| B2/25 | DL | 1965 | alt | 2358 | 0/4 | 2363.13 | -5.13 |
| B2/25 | UL | 1885 | alt | 2262 | 0/4 | 2363.13 | -101.13 |
| B30 | DL | 2355 | direct | 2355 | 0/4 | 2363.13 | -8.13 |
| B30 | UL | 2310 | direct | 2310 | 0/4 | 2363.13 | -53.13 |
| B41 TDD | TDD | 2630 | direct | 2630 | 0/4 | 2400 | +230 |
| B4/66 | DL | 2135 | alt | 2562 | 0/4 | 2400 | +162 |
| B4/66 | UL | 1735 | fuera | - | - | - | - |
| B66 | DL | 2175 | alt | 2610 | 0/4 | 2400 | +210 |
| B66 | UL | 1775 | fuera | - | - | - | - |
| B5 | DL | 880 | fuera | - | - | - | - |
| B5 | UL | 835 | fuera | - | - | - | - |
| B12 | DL | 737 | fuera | - | - | - | - |
| B12 | UL | 707 | fuera | - | - | - | - |
| B13 | DL | 751 | fuera | - | - | - | - |
| B13 | UL | 782 | fuera | - | - | - | - |
| B14 | DL | 763 | fuera | - | - | - | - |
| B14 | UL | 793 | fuera | - | - | - | - |
| B17 | DL | 740 | fuera | - | - | - | - |
| B17 | UL | 710 | fuera | - | - | - | - |
| B48 TDD | TDD | 3600 | fuera | - | - | - | - |
| B71 | DL | 630 | fuera | - | - | - | - |
| B71 | UL | 676 | fuera | - | - | - | - |

## Pendientes exploratorias por grupo

| Centro PLL MHz | Modo | MS/s | Serie 01 pendiente | Score | Serie 02 pendiente | Score |
|---:|---|---:|---:|---:|---:|---:|
| 2363.13 | alt | 40 | -0.84 | 0.2515 | -0.82 | 0.2129 |
| 2363.13 | alt | 80 | -0.84 | 0.3650 | -0.84 | 0.5392 |
| 2363.13 | direct | 40 | -1.00 | 0.2165 | -1.00 | 0.2649 |
| 2363.13 | direct | 80 | -1.00 | 0.3547 | -1.00 | 0.3165 |
| 2400 | alt | 40 | -0.84 | 0.1619 | -0.84 | 0.3950 |
| 2400 | alt | 80 | -0.84 | 0.3695 | -0.82 | 0.4241 |
| 2400 | direct | 40 | -1.00 | 0.1649 | -1.00 | 0.2219 |
| 2400 | direct | 80 | -1.00 | 0.2386 | -1.00 | 0.2779 |

Delta = PLL solicitado menos centro. La proximidad no permite extrapolar pendientes.
Ni WINDOW ni los perfiles demuestran enganche, recepcion LTE, capacidad de TX o cobertura.
