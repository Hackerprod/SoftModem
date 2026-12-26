# Sensibilidad sintetica LTE

Semilla 20261222. Cada fila contiene 32 pares, 32 negativos de ruido y 32 de PSS sola.
Fallos = omisiones + errores de tiempo + errores de identidad, duplex o mitad.
Los controles se reutilizan entre filas. FP cuenta detecciones en cada control negativo.

| Canal | Hz | SNR dB | Aciertos | Fallos | Omisiones | Tiempo | Identidad | FP ruido | FP PSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| directo | -7500 | 6 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
| directo | -3750 | 6 | 32 | 0 | 0 | 0 | 0 | 0 | 0 |
| directo | 0 | 6 | 32 | 0 | 0 | 0 | 0 | 0 | 0 |
| directo | 3750 | 6 | 32 | 0 | 0 | 0 | 0 | 0 | 0 |
| directo | 7500 | 6 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
| corto | -7500 | 6 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
| corto | -3750 | 6 | 31 | 1 | 0 | 1 | 0 | 0 | 0 |
| corto | 0 | 6 | 32 | 0 | 0 | 0 | 0 | 0 | 0 |
| corto | 3750 | 6 | 30 | 2 | 1 | 1 | 0 | 0 | 0 |
| corto | 7500 | 6 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
| largo | -7500 | 6 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
| largo | -3750 | 6 | 3 | 29 | 29 | 0 | 0 | 0 | 0 |
| largo | 0 | 6 | 31 | 1 | 0 | 1 | 0 | 0 | 0 |
| largo | 3750 | 6 | 7 | 25 | 25 | 0 | 0 | 0 | 0 |
| largo | 7500 | 6 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
| directo | -7500 | 0 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
| directo | -3750 | 0 | 11 | 21 | 21 | 0 | 0 | 0 | 0 |
| directo | 0 | 0 | 30 | 2 | 2 | 0 | 0 | 0 | 0 |
| directo | 3750 | 0 | 10 | 22 | 22 | 0 | 0 | 0 | 0 |
| directo | 7500 | 0 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
| corto | -7500 | 0 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
| corto | -3750 | 0 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
| corto | 0 | 0 | 12 | 20 | 20 | 0 | 0 | 0 | 0 |
| corto | 3750 | 0 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
| corto | 7500 | 0 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
| largo | -7500 | 0 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
| largo | -3750 | 0 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
| largo | 0 | 0 | 1 | 31 | 31 | 0 | 0 | 0 | 0 |
| largo | 3750 | 0 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
| largo | 7500 | 0 | 0 | 32 | 32 | 0 | 0 | 0 | 0 |
