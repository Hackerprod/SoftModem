# Por que SF5 falla en la torre de 2165 MHz

**No es un fallo del programa.** El identificador trata igual SF0 y SF5. En esa torre la sincronizacion de SF5 llega bastante mas debil que la de SF0, por debajo de lo que el identificador necesita. No hace falta corregirlo para conectar: basta sincronizar con SF0.

## Pruebas (2026-12-22, solo recepcion, firmware de `placa_relativa` sin cambios)

| Prueba | SF0 | SF5 |
|---|---|---|
| Torre de 2165 MHz y sus copias a multiplos de 16 MHz | 53/56 confirmadas | 0/56 |
| Pico PSS mediano en 2165 MHz (16 capturas de cada una) | 0,74 | 0,36 |
| Otra torre, 1935 MHz (8 capturas de cada una) | 3/8, pico 0,52 | 0/8, pico 0,50 |

`banco.c` ejecuta en la PC `pss.c`, `sss.c` y `synth.c` de NoModem sin tocarlos (solo cambia la FFT). 200 celdas ficticias por casilla:

| Pico PSS | SF0 identificadas | SF5 identificadas |
|---:|---:|---:|
| 0,72 | 200 | 200 |
| 0,62 | 172 | 168 |
| 0,55 | 60 | 58 |
| 0,50 | 2 | 8 |
| 0,44 o menos | 0 | 0 |

En la segunda torre ambas subtramas llegan igual de fuertes, y 3/8 frente a 0/8 no es una diferencia significativa con tan pocas muestras.

## Lo que no esta demostrado

La causa de que SF5 llegue mas debil. Es compatible con TS 36.211 6.11.1.2, que no garantiza la misma antena entre transmisiones de la PSS, y la celda anuncia 4 puertos. Tambien podria ser interferencia en SF5. Se distingue moviendo o girando la antena de la placa: si es la antena de la torre, la relacion entre SF0 y SF5 cambia.

## Repetir

`python escucha.py lista salida.jsonl 16 2165020 1935020` (requiere pyserial, reinicia la placa por COM4) y `python analiza.py salida.jsonl`. El banco se compila con MSVC: `cl /O2 /std:c11 /D_USE_MATH_DEFINES /DBURST=16380 /FI<ruta>\compat.h /I<NoModem>\apps\cell_scan\main banco.c` mas `pss.c`, `sss.c` y `synth.c` de esa carpeta.
