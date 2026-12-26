# Confirmación SF0 con selección normalizada

En 288 capturas objetivo hubo 53 ráfagas con pico primario suficiente. De 52 comparables, 46 mejoraron en la hipótesis congelada. Se aceptó una referencia normalizada y ninguna original. En 144 capturas de control y en ambas permutaciones no hubo aceptaciones. La réplica coincidió en los 80 registros de adquisición.

El comando norm solo usa el candidato normalizado filtrado para anclar y seguir. La tercera orden a 2165 MHz obtuvo dos coincidencias de las dos sondas a 40 MS/s y reidentificó la misma celda en 2 de 16 capturas posteriores. Ninguno de los tres predictores consiguió un CRC válido. Dos ventanas del predictor actualizado quedaron fuera de rango. Los 933 periodos omitidos corresponden a los intervalos entre las 16 capturas y excluyen la espera previa. Con solo dos referencias, p95_samples representa el mayor residuo observado y no una estimación fiable. El contador tracked_interblock incluye una reidentificación anterior o coincidente con la segunda captura del par, sin implicar que esta ya aprovechara la corrección. No hubo pares confirmados.

## Método

Prueba de recepción pública en el ESP32-S3. El detector de referencia selecciona una fase de muestreo por pico, puntúa los formatos y mitades, conserva el mejor candidato por raíz y aplica los filtros antes de exigir SF0. El segundo detector divide el producto complejo de cada tono por la raíz cuadrada de la potencia estimada del canal en ese tono más el 1 % de la media de los 62 tonos. El objetivo es limitar el peso de los tonos dominantes sin amplificar en exceso los mínimos. Se recalcula la energía de referencia. No cambian los umbrales.

Cada línea G incluye cuatro comprobaciones internas de réplica y, por cada brazo, métrica máxima, margen sobre 1,8 veces el segundo valor del mismo candidato, aceptación SF0 y cambio de candidato frente al original. El máximo sin filtros puede diferir del ganador aceptado. Los brazos son original, normalizado, original permutado y normalizado permutado. La permutación usa (17 k) módulo 62. El campo frozen puntúa con normalización la hipótesis original sin volver a elegir. Se descartan los máximos nulos para comparar puntuaciones y se conservan todos los registros al contar aceptaciones.

[Plan](plan.json) · [Serie y consultas](ensayos.json) · [Resumen](resumen.txt) · [Binario](bin/cell_scan.bin) · [Integridad](SHA256SUMS)

Ejecutar python analiza.py desde la carpeta y tests/probar.cmd desde un directorio de compilación con MSVC. Para ESP32-S3 aplicar overlay sobre NoModem c47d28d62d4e1b0a96826e987c8fd857d81acecb y compilar apps/cell_scan con ESP-IDF 5.5.3. Cada comando UART0 a 115200 termina en LF tras READY y parte de un reinicio. Las consultas getThingEvents son acumuladas desde el inicio. Sin transmisión ni carga de claves comerciales.
