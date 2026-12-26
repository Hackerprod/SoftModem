# Hito de recepción LTE en ESP32-S3

**SKYNET confirmó información pública del MIB por PBCH en la placa.** Las confirmaciones indican 50 PRB (10 MHz) y cuatro puertos. Quedan pendientes una evaluación física de CFI, la lectura local de SIB1 y la demostración de registro por radio.

## Seguimiento local

En la [serie pasiva](radio/microcore_rx/passive_long/REPORT.md) hubo adquisición en tres de cuatro intentos. El 01 agotó el barrido sin adquirir. La tabla recoge las [confirmaciones estrictas](radio/microcore_rx/passive_long/diagnostic/arms.csv) con captura y predicción adaptativas, `cap1 pred1`. Los tiempos son segundos desde el inicio del seguimiento.

| Sesión | Ventanas confirmadas | Segundos con confirmación |
|---|---:|---|
| 02 B | 28/36 | De 5 a 140, cada 5 segundos |
| 03 B | 8/36 | 15, 55, 85, 100, 125, 140, 155, 160 |
| 04 A | 5/36 | 15, 30, 40, 75, 95 |

En total se confirmaron 41 de 108 ventanas. Solo 02 confirmó a los 60 y 120 segundos. Ninguna confirmó a los 180. Las ventanas consecutivas están correlacionadas.

En el [ensayo físico separado de CFI](radio/placa_cfi/README.md) hubo MIB en 13 de 26 pruebas completas. Ninguna de las 78 capturas alcanzó la coherencia mínima de 0,80. El máximo fue 0,606. Por tanto, no hubo CFI evaluable y queda indeterminada la capacidad de decodificarlo en esas condiciones.

## Alcance de NoModem y siguiente evidencia

La [revisión local c47d28d](../NoModem/docs/getting-started.md#L38-L40) documenta SIB1 para 10 MHz y dos puertos. Su [scan.c original](../NoModem/apps/cell_scan/main/scan.c#L410) restringía los detalles a dos puertos. El [PR 21 de NoModem](https://github.com/jonathanmuller/NoModem/pull/21), ya fusionado, reportó en Argentina recepción a 10 MHz con cuatro puertos. En una celda obtuvo MIB 3/5 y SIB1 3/5. En otra obtuvo MIB 4/5 y SIB1 0/5. Son resultados externos de recepción y no acreditan registro.

La copia independiente revisada en `961c3ac1c07193c6ed492eb3cc1704ffa9005651` incluye la fusión `17465f8` y los cambios `8f1687b` y `36f2d3d`. Esos cambios no modificaron `components/lte_ue`.

El siguiente hito local sería reproducir la lectura de SIB1 con cuatro puertos, conservando la evidencia de CFI, los controles y los fallos por etapa. También falta demostrar continuidad a 180 segundos. El MIB por sí solo no identifica al operador ni acredita una sesión de datos.
