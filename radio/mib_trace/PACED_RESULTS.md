# PACED · Resultados de la comparación física de SIB1

[Protocolo y decisión previa](PACED_PROTOCOL.md) · [Dos controles y procedencia](PACED_CONTROL.md) · [Pilotos y dispersión](PACED_PILOTS.md) · [Evolución temporal y prefijo](PACED_TIME.md)

**Integridad de los dos controles aprobada. Integridad principal fallida,
7/8.** El ESP32-S3 recibió 541 asignaciones comparables en los siete
reinicios admitidos. Al ponderar por la potencia estimada del canal se
pasó de 393 a 452 aceptaciones estrictas sobre las mismas componentes
(72,6 % a 83,5 %). Las 59 recuperaciones y cero pérdidas en los datos
admitidos describen lo observado. No se emite el dictamen de
repetibilidad ni el de magnitud fijado para ocho sesiones. Tampoco
se ha demostrado recepción sostenida cada 40 ms.

La dispersión de las magnitudes ecualizadas distinguió mejor que los
pilotos finales los aciertos de los fallos dentro de un mismo reinicio.
Se observó una degradación tardía, concentrada en lecturas sin detección
del prefijo cíclico. No hubo pérdida de registros del informe en ninguno
de los diez barridos. No se deduce de ello la causa del incidente anterior.

## Integridad y veto

Se hicieron dos controles y dos bloques de cuatro reinicios. En la
serie principal se recibieron 1.664 Y1, 768 T1, 32 sondeos y 832
posiciones. Los 824 intervalos pertenecen al calendario de siete
transiciones de dos pasos y 96 de seis por sesión. Hubo un veto
independiente de la entrega al PC en A2. Todos los demás reinicios
se completaron y se mantuvo el orden de B. La muestra admitida
contiene 1.456 Y1, 672 T1, 28 sondeos, 728 posiciones y 721
intervalos. Las copias repiten la misma observación.

En el sondeo previo SF5 de A2, fase de decimación cero, la raíz principal
obtuvo 0,320064 y la mejor alternativa local 0,274840. El requisito
es una alternativa estrictamente inferior a 0,25 en cada sondeo. Las
otras tres dieron 0,169639, 0,048793 y 0,040770. La secundaria en ese
primer sondeo fue débil (0,137314). La fase de decimación es distinta
de la fase de transmisión de SIB1. La comparación procede del mismo
retardo y frecuencia en un instante anterior al barrido. No prueba
presencia de otra celda ni explica los fallos de las demás sesiones.

En los diez reinicios, incluidos los controles y A2, la referencia
secundaria fue fuerte en los 20 sondeos de SF0 y en cero de 20 de SF5.
Antes de PACED fueron 148 de 148 y 7 de 148 en los 74 barridos con Y1.
En dicho historial hubo un veto comparable por alternativa, ANGLE B4
en SF5 en la otra fase de decimación. No se descarta ningún sondeo
para aceptar un barrido. Tampoco se cuentan las dos decimaciones del
mismo sondeo como dos adquisiciones independientes.

## Cobertura y aceptación por reinicio

De 640 posiciones de doble decisión programadas, 80 corresponden a A2,
con 75 asignaciones excluidas y cinco ausencias. En las 560 restantes
faltaron 19 asignaciones. De las 128 posiciones de identidad previstas
se excluyeron 16 con A2 y faltaron cuatro asignaciones en las admitidas.
Las 108 identidades verificables coincidieron (87 aceptaciones, 21
rechazos). En todas las celdas de las siete sesiones admitidas hubo al
menos una identidad y ocho comparaciones.

U usa el peso original y W la potencia estimada relativa de la pareja de
recursos. El primer dígito es la aceptación estricta en U y el segundo
en W. Hay 80 posiciones y 16 identidades previstas por reinicio. El
saldo es 01 menos 10. Los aciertos dobles tuvieron bytes idénticos.
La columna de identidades aceptadas cuenta una vez cada identidad.

| Sesión | Modo | Identidades | Aceptadas | Comparables | 11 | 10 | 01 | 00 | U | W | Saldo |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A1 | 2 | 16 | 13 | 78 | 60 | 0 | 14 | 4 | 60 | 74 | 14 |
| A2 | 3 | Excluida | — | — | — | — | — | — | — | — | — |
| A3 | 2 | 13 | 5 | 72 | 26 | 0 | 11 | 35 | 26 | 37 | 11 |
| A4 | 3 | 16 | 16 | 80 | 74 | 0 | 6 | 0 | 74 | 80 | 6 |
| B1 | 2 | 15 | 10 | 74 | 44 | 0 | 9 | 21 | 44 | 53 | 9 |
| B2 | 3 | 16 | 14 | 80 | 53 | 0 | 10 | 17 | 53 | 63 | 10 |
| B3 | 2 | 16 | 15 | 80 | 76 | 0 | 4 | 0 | 76 | 80 | 4 |
| B4 | 3 | 16 | 14 | 77 | 60 | 0 | 5 | 12 | 60 | 65 | 5 |
| Admitidas | | 108 | 87 | 541 | 393 | 0 | 59 | 89 | 393 | 452 | +59 |

A4 y B3 lograron 80/80 con W sobre el programa espaciado. En las
560 posiciones admitidas y programadas, U recibió 393 y W 452.
Respecto a lo previsto en los ocho reinicios, hay 393 y 452
aceptaciones verificadas sobre 640 oportunidades, con las 80 de A2
sin voto. En A, 160/230 frente a 191/230 comparables. En B, 233/311
frente a 261/311. Por cruce A modo 2, A modo 3, B modo 2 y B modo 3
se observaron saldos de 25, 6, 13 y 15 en las sesiones admitidas.
A modo 3 tiene un solo reinicio utilizable. El umbral de magnitud
de 67/640 no se recalcula sobre un denominador menor.

| Grupo admitido | Plan | 11 | 10 | 01 | 00 | Ausente | Saldo | Recuperación | Pérdida |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Fase 0 RV0 | 160 | 105 | 0 | 16 | 29 | 10 | 16 | 16/45 | 0/105 |
| Fase 2 RV2 | 120 | 91 | 0 | 9 | 18 | 2 | 9 | 9/27 | 0/91 |
| Fase 4 RV3 | 160 | 101 | 0 | 22 | 31 | 6 | 22 | 22/53 | 0/101 |
| Fase 6 RV1 | 120 | 96 | 0 | 12 | 11 | 1 | 12 | 12/23 | 0/96 |
| U primero | 280 | 193 | 0 | 27 | 49 | 11 | 27 | 27/76 | 0/193 |
| W primero | 280 | 200 | 0 | 32 | 40 | 8 | 32 | 32/72 | 0/200 |
| Modo 2 | 320 | 206 | 0 | 38 | 60 | 16 | 38 | 38/98 | 0/206 |
| Modo 3 | 240 | 187 | 0 | 21 | 29 | 3 | 21 | 21/50 | 0/187 |
| Paridad 0 | 280 | 193 | 0 | 31 | 46 | 10 | 31 | 31/77 | 0/193 |
| Paridad 1 | 280 | 200 | 0 | 28 | 43 | 9 | 28 | 28/71 | 0/200 |

En los 393 aciertos dobles W requirió menos iteraciones en 188 casos,
las mismas en 180 y más en 25. No hubo observación exclusiva de U
en los siete reinicios, por lo que no hay contraste 01 frente a 10
en la serie principal. En los controles separados sí se vio una
pérdida con W. No hay garantía individual de mejora.

## Reproducción y ámbito

Se conservaron los tres archivos y la misma imagen verificada en
flash. Horas UTC del 26 de diciembre de 2026.

| Bloque | Intervalo | SHA-256 del archivo |
|---|---|---|
| A (`paced_a.json`, archivo local) | 10:30:00 a 10:31:48 | A3B82B732108042644027922728E07C943DE7DAA2220BAD1210B94158F8155B1 |
| B (`paced_b.json`, archivo local) | 10:31:50 a 10:33:40 | A1AA032EFBFDE849B49395B13CCB2E7D56B68B0E67A57CE4BFA5466C80FFAEEB |

~~~text
python -B paced_metrics.py paced_b.json
python -B paced_quality.py paced_a.json paced_b.json
~~~

Las dos lecturas devuelven 2 por el veto en A2. Las salidas se
contrastaron con el mismo Python en modo optimizado. No se repitió
ningún intento. No hubo registro de abonado, emisión ni tráfico de
usuario. Las tres consultas posteriores al proveedor mostraron cero
eventos, cero bytes y ninguna sesión de datos. La recepción pasiva
de información pública no demuestra el enlace bidireccional.

## Sol D

PASS de integridad del transporte y de la reconstrucción independiente.
Sol verificó los dos controles, la cronología y los extremos de
ventana, los seis grupos, ambos envíos, CRC, enlaces, procedencia y
la separación de los 1.040 cuerpos Y1 y 480 T1 nuevos respecto de los
anteriores. No hay repeticiones exactas entre intentos. La serie
principal queda en 7/8. Las observaciones próximas se relacionan en
el tiempo. El ensayo no permite identificar una causa física ni
seleccionar el peso para producción.
