# Decodificación de CFI en el ESP32-S3

Se ejecutó la función de producción `esp_sdr_cfi4` con muestras sintéticas de dos símbolos OFDM. El generador en Python y NumPy sintetiza formas de onda a partir de la referencia de frecuencia independiente, añade prefijos cíclicos y convierte de 15,36 a 16 millones de muestras por segundo. La placa evalúa el mismo bloque variando el inicio en unidades de la rejilla de 15,36 MHz. No intervienen la antena, la SoftSIM ni el GPS.

| Error de inicio | CFI 1, 2 y 3 correctos | Falsos positivos en los tres controles |
|---|---:|---:|
| 0 | 3/3 | 0/3 |
| +6 | 3/3 | 0/3 |
| −6 | 3/3 | 0/3 |
| +135 | 0/3 | 0/3 |
| −135 | 0/3 | 0/3 |

Los casos 0 a 2 corresponden a CFI válidos. El 3 es el reservado, el 4 usa otra secuencia y el 5 es ruido puro. En el caso 4 el detector de control reconoció la secuencia alternativa a 0 y ±6 y el resultado principal fue cero. Todas las llamadas devolvieron código de ejecución 0. Las 30 observaciones son una batería determinista, no 30 señales independientes. La diferencia entre los dos grupos de desfases muestra sensibilidad del decodificador al inicio elegido. No identifica por sí sola la causa que impide la sincronización por radio.

Para reproducir el ensayo, aplica el contenido de `overlay` a una copia de NoModem en la revisión `c47d28d62d4e1b0a96826e987c8fd857d81acecb`. Desde `apps/cell_scan`, ejecuta `python -B tests/make_cfi_iq.py` y compila con ESP-IDF 5.5.3 para ESP32-S3. El binario es solo la aplicación. [Observaciones y versión](ensayos.json).
