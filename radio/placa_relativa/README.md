# Sincronización de SoftModem con referencia relativa

El ESP32-S3 recibió las 32 referencias SF0 esperadas y ninguna de las 32 referencias SF5. No hubo confirmaciones de la subtrama opuesta ni bloqueos del prefijo cíclico. El resultado se reprodujo en las dos sintonías. La posición dentro del bloque y la alternancia de tramas no explican por sí solas la diferencia.

## Cómo se midió

Cada una de las cuatro órdenes principales produjo 16 observaciones. Tras los intentos de lectura del MIB se tomó como origen el instante programado de la última SF0 con PSS/SSS coincidentes y dentro de la ventana de captura. El diagnóstico se ejecuta sin modificar los criterios de MIB. Las cuatro órdenes utilizaron `relative_sf0`. Ninguna tuvo dos MIB coherentes que permitieran usar el número de trama como ancla. Los dos controles no tuvieron ancla y quedaron fuera del análisis.

A y C representan SF0 en dos tramas consecutivas del ciclo local de 20 ms. B y D representan SF5 en esas tramas. Las rotaciones fueron ABDC, BCAD, CDBA y DACB. La paridad local no determina una paridad absoluta de red entre órdenes.

| Condición | Confirmadas | Débiles | Sin identificación | Pico mediano |
|---|---:|---:|---:|---:|
| A | 16/16 | 0 | 0 | 0,760 |
| B | 0/16 | 4 | 12 | 0,3885 |
| C | 16/16 | 0 | 0 | 0,7905 |
| D | 0/16 | 4 | 12 | 0,4165 |

En cada posición del bloque se reconocieron 8 de 8 SF0 y 0 de 8 SF5. Las 64 capturas quedaron dentro de la ventana. La ausencia de confirmación no permite distinguir entre una ventana desplazada, una limitación de detección y las condiciones de la señal. No hubo registro de abonado ni transferencia de datos.

## Reproducción y evidencia

El campo `phasevec` en [ensayos.json](ensayos.json) registra estado, bloqueo, pico en milésimas, edad en ms y demora en ciclos. Los estados 0 a 6 indican coincidencia, señal débil, identificación ausente, otra celda, subtrama opuesta, fallo de captura y exclusión temporal. [Plan previo](plan_original.json).

Para compilar, aplica el contenido de `overlay` sobre NoModem en la revisión `c47d28d62d4e1b0a96826e987c8fd857d81acecb`. Compila `apps/cell_scan` con ESP-IDF 5.5.3 para ESP32-S3. El binario incluye solo la aplicación. Tras el ensayo se verificaron el binario instalado y la tabla de particiones.
