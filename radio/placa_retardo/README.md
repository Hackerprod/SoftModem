# Diagnóstico de retardo en el ESP32-S3

El firmware mide la sincronización de la subtrama LTE SF5 en recepción pasiva. La placa de prueba queda a la espera de comandos por UART0 en COM4 a 115200 baudios. Mientras esté instalado este firmware, el GPS de producción permanece en pausa. Su copia verificada de 3 MiB está en `D:\SkynetScratch\gps-preserve-273225\factory.bin`, fuera del paquete. La aplicación comienza en `0x10000`. El binario distribuido solo contiene la aplicación.

## Medición

El comando `mib <frecuencia_kHz> <rondas>` termina en LF. Cada ronda incluye seis capturas de búsqueda. Tras la búsqueda se realizan hasta seis intentos de leer el bloque de información básica (MIB). Si se cumplen los criterios de la placa, el receptor evalúa hasta seis capturas SF5.

En cada captura válida se comparan dos predicciones con el inicio estimado por la señal de referencia CRS. Ambas aplican la misma deriva de reloj. A descuenta 2100 ciclos y B omite ese descuento. A 240 MHz equivalen a 8,75 microsegundos o 134,4 muestras de la rejilla del decodificador. La decisión habitual del firmware conserva el descuento. El ensayo no cambia la recepción MIB ni los umbrales.

Cada elemento de `delay_vec` tiene el formato `A/B/edad_ms/deltaPSS`. Los dos primeros valores son predicción menos inicio CRS, con signo y en muestras. El tercero es la edad del ancla de tiempo. El último mide inicio PSS menos inicio CRS. Una `x` indica que la búsqueda independiente PSS/SSS no confirmó la misma celda y subtrama. Los cuatro contadores de `delay_reason` corresponden a anclas insuficientes, dispersión, fallo de predicción de la última ancla e incertidumbre excesiva.

## Reproducción

Usa una exportación limpia de NoModem en la revisión `c47d28d62d4e1b0a96826e987c8fd857d81acecb`. Copia el contenido de `overlay` sobre la exportación respetando las rutas. Con ESP-IDF 5.5.3 activado, ejecuta `idf.py set-target esp32s3` y luego `idf.py build` desde `apps/cell_scan`. La compilación incluye la comprobación de enlace `no_tx.cmake`.

Desde este paquete ejecuta `python -B analizar.py` para contrastar `ensayos.json` con `plan_original.json`. Cada orden se evalúa por separado, aunque repita la frecuencia y el número de rondas. Los controles se informan aparte. Consulta [los resultados y límites](RESULTADOS.md).

