# Comparación global de SSS

Los dos detectores procesaron las mismas capturas. Las 79 comparaciones con la réplica coincidieron. En la búsqueda inicial hubo 2 aceptaciones normalizadas entre 36 ráfagas que superaron el filtro primario y en la repetición hubo 1 entre 28. El original obtuvo 0 entre 64. No hubo aceptaciones en los 15 registros de control ni en las permutaciones. En 57 de 61 casos objetivo evaluables mejoró la puntuación de la misma hipótesis. El banco de escritorio pasó 54 comparaciones, incluidas 24 señales limpias y 24 de ruido puro.

Este firmware usa la rama original para decidir si inicia la lectura del MIB. Las tres aceptaciones diagnósticas justifican una prueba independiente y no confirman por sí mismas la recepción estable.

## Método

Prueba de recepción pública en el ESP32-S3. El detector de referencia selecciona una fase de muestreo por pico, puntúa los formatos y mitades, conserva el mejor candidato por raíz y aplica los filtros antes de exigir SF0. El segundo detector divide el producto complejo de cada tono por la raíz cuadrada de la potencia estimada del canal en ese tono más el 1 % de la media de los 62 tonos. El objetivo es limitar el peso de los tonos dominantes sin amplificar en exceso los mínimos. Se recalcula la energía de referencia. No cambian los umbrales.

Cada línea G incluye cuatro comprobaciones internas de réplica y, por cada brazo, métrica máxima, margen sobre 1,8 veces el segundo valor del mismo candidato, aceptación SF0 y cambio de candidato frente al original. El máximo sin filtros puede diferir del ganador aceptado. Los brazos son original, normalizado, original permutado y normalizado permutado. La permutación usa (17 k) módulo 62. El campo frozen puntúa con normalización la hipótesis original sin volver a elegir. Se descartan los máximos nulos para comparar puntuaciones y se conservan todos los registros al contar aceptaciones.

[Plan](plan.json) · [Serie y consultas](ensayos.json) · [Resumen](resumen.txt) · [Binario](bin/cell_scan.bin) · [Integridad](SHA256SUMS)

Ejecutar python analiza.py desde la carpeta y tests/probar.cmd desde un directorio de compilación con MSVC. Para ESP32-S3 aplicar overlay sobre NoModem c47d28d62d4e1b0a96826e987c8fd857d81acecb y compilar apps/cell_scan con ESP-IDF 5.5.3. Cada comando UART0 a 115200 termina en LF tras READY y parte de un reinicio. Las consultas getThingEvents son acumuladas desde el inicio. Sin transmisión ni carga de claves comerciales.
