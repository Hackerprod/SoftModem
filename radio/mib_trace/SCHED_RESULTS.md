# ESP32-S3 · Programación de capturas de SIB1

[Protocolo](SCHED_PROTOCOL.md) · [Coste previo](COST_RESULTS.md)

## Cambios y comprobación

Astra identificó dos comprobaciones auxiliares por captura. Sol revisó el plan y Luna implementó la comparación transitoria. En la variante rápida se omiten pss_cfi y la búsqueda adicional esp_sdr_dl_sync con crs_cfi. El resultado de estas dos comprobaciones se usaba para estadísticas auxiliares. No se elimina la adquisición inicial PSS/SSS, las confirmaciones MIB ni la comprobación a otra tasa de muestreo. Se conserva el ajuste del prefijo cíclico, CFO del MIB, doble voto CFI, las máscaras de difusión SF5 y control SF6, hasta ocho llamadas de decodificación, CRC y lector UPER.

Se adelanta la programación del siguiente intento retirando ambos sondeos de la ruta crítica. Se usa el primer instante disponible en la misma rejilla corregida por deriva y con 2 ms de guarda. Las muestras se reciben de forma secuencial. No se cambia la frecuencia ni se reducen los requisitos de aceptación. El tiempo de calcular el índice se midió aparte. La columna de espera agrupa espera y captura de hardware. Los sondeos omitidos se muestran como no medidos.

Se ejecutó primero una comprobación con nueve reinicios. Sobre cada una de 108 capturas se calculó la salida rápida antes de los sondeos y la original después. Se restauraron el CFO y los contadores de la primera ejecución. Las dos rutas compartieron muestras y estado de la PHY, con orden fijo. Esto no demuestra independencia del estado. Hubo cero diferencias en votos, máscaras, CFI de asignación, longitud, bytes y estado del lector. 102 asignaciones y cinco mensajes válidos. No se guardaron muestras, ubicaciones ni mensajes. El banco se limitó a recepción de difusión pública.

## Cronometría alternada

Las series A y B usaron el mismo binario, alternando la ruta en cada reinicio y cambiando cuál se ejecutó primero. Se suma el número de pasos de 20 ms saltados entre programaciones sucesivas y se divide por el número de transiciones dentro del mismo reinicio. No se incluyen los intervalos antes del primer intento ni después del último. Un paso omitido no equivale a un mensaje válido perdido.

**Sol D — PASS de programación.** Ambas series superaron el 20 % predefinido. La mediana de saltos por barrido bajó de 49 a 19 en A y de 41 a 21 en B.

| Serie | Original, saltos / transiciones | Rápida, saltos / transiciones | Reducción | SIB1 original / rápida |
|---|---:|---:|---:|---:|
| A | 229/55 | 76/44 | 58,52 % | 4/17 |
| B | 176/44 | 107/55 | 51,36 % | 3/14 |
| Ambas | 405/99 | 183/99 | 54,81 % | 7/31 |

Hubo 108 intentos por ruta, 101 asignaciones ordinarias en cada una y 105 frente a 103 inferencias de CFI 1. Los 216 intentos programados se capturaron sin errores, fallos de tiempo ni positivos del control SF6. Hubo 7 y 31 SIB1 con CRC y UPER válidos. Los reinicios usaron señales diferentes. La diferencia de mensajes es descriptiva y no demuestra una mejora de la calidad de radio.

| Tiempo medio por intento en ms | Original | Rápida |
|---|---:|---:|
| Cálculo del instante | 0,076 | 0,052 |
| Espera y adquisición | 8,841 | 18,778 |
| Ajuste CP | 1,227 | 1,261 |
| Sondeo PSS auxiliar | 28,141 | Omitido |
| Sondeo CRS auxiliar | 27,067 | Omitido |
| Inspección de control y datos | 37,585 | 36,830 |

Los índices de rejilla equivalen a intervalos medios nominales de 101,82 y 56,97 ms, unas 9,82 y 17,55 capturas/s durante el barrido. No se guardaron marcas individuales para reconstruir el intervalo físico exacto ni se midió operación continua. Los 55,21 ms medios ahorrados en sondeos no se traducen íntegramente en cadencia porque la captura se alinea con la rejilla.

Astra revisó también la posibilidad de reducir la guarda. Recibir 16.380 muestras a 16 MS/s ocupa unos 1,024 ms. Sumados a la inspección rápida media, ajuste CP y guarda, el presupuesto supera los 40 ms incluso sin otros costes. Reducir la guarda no garantiza llegar antes y arriesga perder plazos. Se mantuvo. Para valorar más cambios conviene medir el margen hasta el siguiente plazo por transición e identificar qué cálculos pueden adelantarse sin interferir con el único banco de recepción.

## Reproducción

Usar la revisión de NoModem y entorno ESP-IDF del [ensayo de referencia](FULL_RESULTS.md). Ejecutar rebuild_sched.ps1 con Repo y Stage nuevo. El binario sched.bin contiene los tres modos. El prefijo de comando fast habilita el modo rápido y pair ejecuta la comprobación doble. Sin prefijo se conserva la ruta original. Los registros usan sufijos pair, a y b. Los comandos de auditoría solo requieren los archivos locales y Python sin optimizaciones.

~~~text
python -B audit_full.py sched.bin sched_pair.json sched_a.json sched_b.json
python -B audit_sched.py sched_pair.json sched_a.json sched_b.json
python -B report_sched.py
~~~

## Reinicios

Pasos son oportunidades programadas. Los tiempos medios corresponden a una captura. Trabajo mide inspect_capture, no el intervalo entre capturas. La serie de pares incluye trabajo duplicado y se excluye de las comparaciones de cadencia.

| Serie | Reinicio | Modo | Pasos | Capturas | Saltos | Enlaces | Asignaciones | UPER | PSS ms | CRS ms | Trabajo ms |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| pair | 1 | par | 12 | 12 | 63 | 11 | 11 | 0 | 25.940 | 27.164 | 37.661 |
| pair | 2 | par | 12 | 12 | 59 | 11 | 12 | 0 | 11.996 | 27.160 | 38.290 |
| pair | 3 | par | 12 | 12 | 53 | 11 | 10 | 1 | 5.100 | 27.114 | 36.393 |
| pair | 4 | par | 12 | 12 | 58 | 11 | 11 | 0 | 12.040 | 27.140 | 37.661 |
| pair | 5 | par | 12 | 12 | 79 | 11 | 12 | 0 | 46.499 | 26.947 | 38.291 |
| pair | 6 | par | 12 | 12 | 71 | 11 | 12 | 3 | 32.687 | 27.071 | 37.744 |
| pair | 7 | par | 12 | 12 | 78 | 11 | 11 | 0 | 46.429 | 26.967 | 37.924 |
| pair | 8 | par | 12 | 12 | 58 | 11 | 11 | 0 | 12.003 | 27.099 | 37.447 |
| pair | 9 | par | 12 | 12 | 55 | 11 | 12 | 1 | 5.101 | 27.184 | 38.200 |
| a | 1 | original | 12 | 12 | 53 | 11 | 12 | 0 | 46.583 | 26.926 | 37.949 |
| a | 2 | rapida | 12 | 12 | 21 | 11 | 12 | 5 | - | - | 37.679 |
| a | 3 | original | 12 | 12 | 49 | 11 | 12 | 0 | 32.664 | 27.016 | 38.387 |
| a | 4 | rapida | 12 | 12 | 17 | 11 | 7 | 0 | - | - | 33.577 |
| a | 5 | original | 12 | 12 | 45 | 11 | 11 | 0 | 25.865 | 27.009 | 37.868 |
| a | 6 | rapida | 12 | 12 | 18 | 11 | 11 | 8 | - | - | 36.038 |
| a | 7 | original | 12 | 12 | 33 | 11 | 11 | 4 | 12.036 | 27.069 | 36.660 |
| a | 8 | rapida | 12 | 12 | 20 | 11 | 12 | 4 | - | - | 36.888 |
| a | 9 | original | 12 | 12 | 49 | 11 | 11 | 0 | 39.549 | 27.080 | 37.594 |
| b | 1 | rapida | 12 | 12 | 22 | 11 | 12 | 4 | - | - | 37.654 |
| b | 2 | original | 12 | 12 | 33 | 11 | 12 | 3 | 5.100 | 27.141 | 37.868 |
| b | 3 | rapida | 12 | 12 | 21 | 11 | 12 | 4 | - | - | 37.553 |
| b | 4 | original | 12 | 12 | 33 | 11 | 9 | 0 | 5.100 | 27.176 | 35.472 |
| b | 5 | rapida | 12 | 12 | 21 | 11 | 11 | 0 | - | - | 37.019 |
| b | 6 | original | 12 | 12 | 49 | 11 | 11 | 0 | 32.740 | 27.115 | 37.765 |
| b | 7 | rapida | 12 | 12 | 22 | 11 | 12 | 4 | - | - | 37.378 |
| b | 8 | original | 12 | 12 | 61 | 11 | 12 | 0 | 53.634 | 27.071 | 38.702 |
| b | 9 | rapida | 12 | 12 | 21 | 11 | 12 | 2 | - | - | 37.684 |
