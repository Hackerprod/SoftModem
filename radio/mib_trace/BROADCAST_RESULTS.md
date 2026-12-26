# Recepción de CFI y SIB1 en ESP32-S3

[Protocolo](BROADCAST_PROTOCOL.md) · [Huellas](BROADCAST_SHA256SUMS) · [Corrección de continua](FACTORS_RESULTS.md)

## Integración y alcance

El generador reutiliza driftpb y make_dcprobe, con la corrección de media aplicada al PBCH antes de compensar la frecuencia. Se exige confirmación actual de la rama B con frecuencia instantánea PSS y media retirada, avance de trama compatible, sonda positiva a otra tasa, 50 PRB, cuatro puertos y tabla REG válida. Se guarda la frecuencia de esa confirmación. El inicio proyectado usa 0,064 muestras por ciclo con CPU a 240 MHz. Se conserva el mismo origen temporal a ambos lados y se extrapola SF5 par con el periodo mediano. Las citas expiradas se saltan de dos en dos tramas. No se extiende automáticamente la corrección a SF5.

Solo difusión pública. La aplicación no registra el dispositivo ni usa una SIM. Se verificaron los símbolos del ELF y el camino RX activo. Las bibliotecas físicas contienen símbolos inactivos de transmisión. No hubo medición externa de emisiones. Los diagnósticos exportan contadores, sin muestras, contenido de mensajes ni identificadores.

## Resultados por reinicio

Las columnas de la sonda son éxitos de dos intentos. Una oportunidad con dos llamadas al decodificador cuenta una sola vez en la columna de asignaciones. El reintento usa el inicio por prefijo cíclico. CRC es la comprobación del transporte y el análisis de SIB1 termina en el campo de banda, sin validar todas las extensiones ASN.1.

| Serie | Sesión | Sonda | Capturas SF5 programadas y obtenidas | Reintentos | Con asignación | CRC | Análisis parcial |
|---|---:|---:|---:|---:|---:|---:|---:|
| Base | 1 | 2 | 12 | 3 | 12 | 3 | 3 |
| Base | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| Base | 3 | 2 | 12 | 7 | 11 | 1 | 1 |
| Base | 4 | 2 | 12 | 1 | 11 | 1 | 1 |
| Pareada | 1 | 1 | 12 | 3 | 12 | 0 | 0 |
| Pareada | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| Pareada | 3 | 1 | 12 | 2 | 11 | 0 | 0 |
| Pareada | 4 | 1 | 12 | 1 | 11 | 1 | 1 |
| Ventanas | 1 | 2 | 36 | 7 | 35 | 0 | 0 |
| Ventanas | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| Ventanas | 3 | 2 | 36 | 8 | 36 | 0 | 0 |
| Ventanas | 4 | 1 | 36 | 2 | 34 | 0 | 0 |
| Frecuencia | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| Frecuencia | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| Frecuencia | 3 | 1 | 12 | 1 | 10 | 0 | 0 |
| Frecuencia | 4 | 1 | 12 | 4 | 12 | 3 | 3 |
| Frecuencia | 5 | 2 | 12 | 2 | 11 | 4 | 4 |
| Frecuencia | 6 | 1 | 12 | 2 | 12 | 5 | 5 |
| Frecuencia | 7 | 1 | 12 | 1 | 12 | 1 | 1 |
| Frecuencia | 8 | 1 | 12 | 2 | 11 | 4 | 4 |
| Frecuencia | 9 | 1 | 12 | 3 | 12 | 4 | 4 |

## Controles e interpretación

- Base. Los 36 intentos dieron 34 asignaciones y cinco transportes con CRC válido y lectura parcial. Hubo 47 llamadas al sumar reintentos. La detección CRS clasificó 29 ráfagas como SF5 pero ninguna alcanzó la coherencia exigida. De las 17 alineadas en la vía PSS solo una superó su umbral y ninguna pasó SSS. Las puertas estrictas no llegaron a votar.
- Pareada. Se registró el CFI que usó el decodificador de control al encontrar cada asignación SI-RNTI. Las 34 de 42 llamadas con asignación usaron CFI 1. El voto de cuatro puertos aplicado justo antes al mismo inicio y frecuencia no emitió una decisión en ninguna de las 42 llamadas. La única lectura parcial ocurrió en la primera llamada de una oportunidad de la sesión 4. No hubo pareja para comprobar identidad.
- Ventanas. Un primer arranque falló con ERR init=-12 antes de adquirir señal. Se conservó en broadcast_windows_live.json y se reinició el plan completo con sumas parciales, reduciendo el almacenamiento estático en 4.344 bytes. No se identificó la reserva exacta que había fallado. Las 108 capturas de tres sesiones admitidas dieron 105 asignaciones, todas con CFI 1, sin CRC válido. Se promediaron los 32 valores ecualizados de las llamadas primarias sin filtrar por resultado. La puntuación media SF5 pasó de 0,432 a 0,627 y 0,741 para tamaños 1, 4 y 12. Hubo 0/108, 1/27 y 1/9 decisiones CFI 1 sin veto SF6. Ambas decisiones positivas pertenecen a la sesión 4. Son ventanas anidadas, no dos réplicas.
- Las medias son por índice de oportunidad, con huecos de tiempo posibles. El valor de CFI podría cambiar dentro de la ventana. La comprobación de cuatro puertos con umbral 0,80 y margen 0,35 se conserva, junto con el control SF6. Una ventana no sustituye al voto individual ni al control de sincronía original.
- La instrumentación añade tiempo entre capturas. Las comparaciones entre reinicios distintos no aíslan ese efecto. Las funciones pdcch_dl_grant y esp_sdr_cfi4 reinician su arena. El código restaura la frecuencia antes del intento original. El correlador auxiliar esp_sdr_pcfich depende de estimaciones globales de los puertos 2 y 3 que no recalcula por sí mismo, por lo que sus contadores no se consideran una referencia independiente.

## Réplica y contraste de frecuencia

En nueve reinicios se confirmó el MIB nueve veces y se habilitaron siete sesiones de SI. De 84 capturas, 80 tuvieron asignación con CFI 1, 21 pasaron CRC y análisis parcial. Hubo seis primeras lecturas y 15 comparaciones posteriores frente a la primera de su propia sesión. Las 15 coincidieron en longitud y bytes. Cinco sesiones ofrecieron al menos dos lecturas. No se comparó el contenido entre sesiones.

CFI 1 obtuvo 0/84 votos individuales, 1/21 en grupos de cuatro y 3/7 en grupos de doce (sesiones 4, 5 y 9), sin veto SF6. El CFI de las asignaciones es la hipótesis utilizada al recuperar control público, no un campo CFI explícito dentro de la asignación.

En 69 oportunidades las frecuencias coincidían y no se repitió la llamada. En las 15 restantes ni el original ni la alternativa con frecuencia del MIB obtuvieron asignación al mantener el inicio. Los 15 reintentos por prefijo cíclico recuperaron seis mensajes tras fallo primario. El registro no cruza ambos conjuntos de 15. Esto motivó comparar directamente los inicios con frecuencia fija.

## Inicio de ventana con la frecuencia del MIB fija

Se hicieron dos llamadas por captura sin seleccionar por éxito. La primera columna de cada pareja usa el inicio original y la segunda el de prefijo cíclico (CP). El orden alterna por oportunidad programada. Las 9 sesiones pasaron la sonda y las 108 capturas se pudieron comparar.

| Sesión | Aciertos sonda | Asignaciones original / CP | CRC y análisis parcial original / CP | CFI 1 en bloque de 12 original / CP |
|---|---:|---:|---:|---:|
| 1 | 2 | 9 / 10 | 0 / 0 | 1 / 1 |
| 2 | 1 | 10 / 12 | 0 / 0 | 0 / 0 |
| 3 | 2 | 11 / 12 | 0 / 0 | 0 / 1 |
| 4 | 1 | 7 / 12 | 5 / 6 | 0 / 0 |
| 5 | 2 | 10 / 12 | 0 / 0 | 0 / 0 |
| 6 | 2 | 8 / 10 | 0 / 0 | 0 / 0 |
| 7 | 2 | 9 / 11 | 1 / 3 | 0 / 0 |
| 8 | 1 | 10 / 10 | 0 / 0 | 0 / 0 |
| 9 | 1 | 11 / 11 | 2 / 2 | 0 / 0 |

Los 92 inicios idénticos coincidieron en decisiones de asignación y transporte. De los 16 diferentes, CP ganó 15 asignaciones (11/11 si se ejecutó en segundo lugar y 4/5 si se ejecutó primero) y 3 CRC (3/11 y 0/5). Sin pérdidas. El beneficio en CRC se concentra en un orden, sin causalidad concluyente. Los umbrales individuales siguieron sin producir votos. Para 4 oportunidades hubo 1/27 por rama, y para 12 hubo 1/9 y 2/9. Los análisis parciales aparecieron en sesiones distintas de las que tuvieron un voto integrado de doce.

La rama original dio 3 primeras lecturas, 2 iguales y 3 distintas. CP dio 3 primeras, 5 iguales y 3 distintas. Las discrepancias se concentran en la sesión 4. Ambas ramas reutilizan señales. No se suman los dos recuentos de discrepancias. Se conservó solo el resultado de comparar longitud y bytes.

## Réplica con orden inverso y comparación de campos

| Sesión | Sonda | Asignaciones original / CP | CRC y análisis parcial original / CP | CFI 1 en bloque de 12 original / CP |
|---|---:|---:|---:|---:|
| 1 | 2 | 9 / 11 | 4 / 4 | 1 / 1 |
| 2 | 2 | 3 / 9 | 0 / 0 | 0 / 0 |
| 3 | 1 | 9 / 12 | 2 / 2 | 0 / 0 |
| 4 | 2 | 10 / 11 | 0 / 0 | 0 / 0 |
| 5 | 1 | 11 / 11 | 1 / 1 | 0 / 0 |
| 6 | 1 | 9 / 12 | 0 / 0 | 0 / 0 |
| 7 | 2 | 10 / 10 | 1 / 1 | 0 / 0 |
| 8 | 2 | 10 / 11 | 1 / 2 | 0 / 0 |
| 9 | 1 | 12 / 12 | 7 / 7 | 0 / 0 |

En esta réplica CP obtuvo 17 mensajes en seis sesiones. Las 11 comparaciones posteriores con la primera lectura de su sesión coincidieron en longitud, bytes y campos. Se compararon los 16 pares que pasaron ambas ramas y todos coincidieron, siempre con inicios iguales. No reapareció el segundo contenido y no se puede determinar la causa de las diferencias anteriores.

En ambas series con frecuencia fija, 183 de 216 inicios coincidieron, con 24 mensajes válidos comunes. Entre los 33 distintos hubo 31 asignaciones adicionales y cuatro mensajes adicionales en CP sin pérdidas, tres de 19 con CP segundo y uno de 14 con CP primero. Son diferencias descriptivas en un solo dispositivo. En total 168 frente a 199 asignaciones y 24 frente a 28 CRC con análisis parcial. CP produjo votos CFI 1 en 3/18 bloques de doce, 1/54 de cuatro y 0/216 individuales. No se ha validado un CFI fiable por subtrama.

## Cierre y reproducción

Sol D validó los recuentos y sus límites. Se confirmó MIB en 39/39 sesiones completas, 34 pasaron a SI y se obtuvieron 480 capturas para SI. Hubo además un arranque fallido por falta de memoria antes de adquirir. El contraste no demuestra registro, tráfico bidireccional, recepción estable ni un análisis ASN.1 completo. Para localizar una discrepancia futura se requiere reproducirla con el comparador activo. Para validar CFI por subtrama hace falta una referencia de control independiente con CFI conocido sobre la misma entrada. No se alteraron los umbrales.

Procedencia y licencia en [sib21](../sib21/README.md) y [sib_compare](../sib_compare/README.md). Se incorporan las rutas pasivas de NoModem 961c3ac1c07193c6ed492eb3cc1704ffa9005651 y la adaptación de los controles de dual_main.c. Las cabeceras srsRAN se documentan por separado de los puertos modificados. Se conservaron las imágenes de prueba. El generador de ventanas actual usa sumas parciales y no reconstruye el intento inicial fallido.

Para revisar sin placa, desde esta carpeta

~~~text
python -B audit_broadcast.py broadcast broadcast_pair broadcast_windows_sum broadcast_contrast
python -B audit_grid.py broadcast_grid
python -B audit_grid.py broadcast_reverse
~~~

Para compilar, usar rebuild_broadcast.ps1 con ESP-IDF 5.5.3, Repo fijado, Stage nuevo y Variant igual al nombre base de imagen. El recolector acepta puerto, imagen y archivo de resultados nuevo. Las imágenes de diagnóstico sustituyen temporalmente la aplicación. El firmware del GPS y las fuentes de MicroCore permanecen separados.

