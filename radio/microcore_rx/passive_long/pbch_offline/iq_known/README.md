# IQ sintética a MIB con inicio y CFO conocidos

**12/12 casos cumplen los criterios congelados.** Coinciden la primera aceptación y los ocho campos de salida del receptor C y ambas evaluaciones exactas. Ocho positivos correctos y cuatro negativos rechazados, sin aceptaciones inesperadas. Se registraron 14 diferencias internas de palabra en segmentos rechazados. Este ensayo de escritorio no mide continuidad ni atribuye causas a pérdidas por radio.

## Entradas y criterios

[freeze.py](freeze.py) generó una sola vez [iq.bin](iq.bin) y [protocol.json](protocol.json) antes de medir. SHA-256 del protocolo `d4f8089256ec14ed1c05a80296a63c6b999369fb8056de989eb0595a70250870`. Se fijaron tolerancias por etapa, posiciones exactas, comprobación de todos los campos y registro separado de diferencias internas. Se usaron exclusivamente doce bloques nuevos de 13000 palabras little endian, I en bits 19 a 10 y Q en 9 a 0, con signo. Pico absoluto máximo 232, sin recorte.

PCI 173, 50 PRB, PHICH extendido, recurso 2, SFN 548 o 551. Los casos 0 a 7 cruzan uno o dos puertos, segmentos 0 y 3 y CFO 0 o +1875 Hz. Los 8 y 9 invierten el bit 5 del CRC antes de codificar. El 10 es silencio y el 11 solo pilotos. El generador usa vectors.encode, pilotos Gold y una serie de Fourier a 16 MS/s con fase continua del CFO. Solo se sintetizan los símbolos 7 a 10, con prefijos 80/72 en la escala de 15,36 MHz. Las ganancias constantes son 1 y 0 o 0,5i.

## Comparación por etapa

[bench.py](bench.py) monta en TEMP el receptor desde dl_rar.c y esp_sdr_rx.h. Usa la rama flotante de demodulación, las funciones de secuencia de srsRAN y el bloque de las líneas 2349 a 2387. [frontend.in](frontend.in) adapta tipos y atributos a MSVC y usa una FFT portátil de base dos en lugar del núcleo de la placa. La cola de run.py recibe las 480 muestras float32 binarias sin reducirlas a signos. La referencia NumPy lee las mismas palabras, interpola por coordenada directa, desrota por fase absoluta, usa FFT doble, estima canales por división de pilotos y resuelve la matriz compleja por pareja. En silencio con canal nulo devuelve ceros.

| Etapa | Máximo error absoluto | Tolerancia absoluta | Relativa |
|---|---:|---:|---:|
| Posiciones por símbolo 48/48/72/72 | 0 | 0 | 0 |
| Tiempo antes de FFT | 0,001985 | 0,02 | 0,0001 |
| FFT completa | 0,062879 | 0,30 | 0,0001 |
| Referencia CRS | 1,72e-8 | 1e-6 | 1e-6 |
| Canales en pilotos | 0,053436 | 0,30 | 0,0001 |
| Canales medios interpolados | 0,051067 | 0,30 | 0,0001 |
| 5760 valores ecualizados | 1,147e-5 | 0,001 | 0,0001 |

Máximos redondeados hacia arriba. Se comprueba finitud y error por elemento con límite absoluto más relativo multiplicado por el módulo de la referencia.

## Decisiones y discrepancias

El Viterbi circular exacto evalúa los 64 estados iniciales con cierre y pesos enteros de precisión arbitraria obtenidos de la representación binaria exacta de cada entrada. Cuenta empates y elige la menor palabra antes del CRC. En [results.json](results.json), por índice de caso, `c` representa la palabra del receptor, `same` la óptima con las mismas muestras C y `numpy` la óptima con muestras de referencia. La cola C original conserva su retorno temprano. Una copia de diagnóstico repite el cálculo hasta tb_viterbi en los cuatro segmentos.

Las dos entradas del exacto dieron la misma palabra en 48/48 segmentos. En silencio empatan las 2^40 palabras en cada segmento. Los otros 44 óptimos son únicos. La traza C coincide en 34/48. De las 14 palabras subóptimas, 9 se alcanzan en el recorrido original y 5 solo en la traza después de una aceptación previa. Todas se rechazan también en el exacto.

- Primera diferencia en la traza completa, caso 0 segmento 1 después del retorno. C eligió E6C274B5C8 y el exacto E6C274A5C8.
- Primera diferencia alcanzable, caso 2 segmento 0. C eligió F518075926 y el exacto DF15875419, con ventaja de correlación 2,828966 sobre la misma entrada. Ambos aceptaron el segmento 3.

## Reproducción y límites

Desde esta carpeta en una consola x64 MSVC con NumPy, ejecutar `python -B bench.py`. Lee los archivos congelados y actualiza results.json y [report.json](report.json), que contiene versiones, compilación, advertencias y huellas. Requiere las fuentes locales de mcrx01 y los módulos vecinos de Python. No ejecutar freeze.py sobre el conjunto sellado. Los fragmentos extraídos mantienen la procedencia AGPL-3.0-or-later incluida en el informe. MSVC advirtió sobre condiciones constantes, código inalcanzable en la rama rápida desactivada y conversiones a uint8_t en la cola original.

No se ensayaron adquisición ciega, estimación de CFO, cuatro puertos, ruido añadido, multitrayecto, otros PCI, FFT de hardware ni coherencia entre bloques. La referencia es un control NumPy y Viterbi propio, no una ejecución completa de srsRAN. Estos negativos no incluyen el caso histórico de PCI erróneo ni permiten estimar una tasa poblacional de falsas aceptaciones.
