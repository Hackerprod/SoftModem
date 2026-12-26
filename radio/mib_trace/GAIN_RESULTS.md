# GAIN · Canales débiles y distorsión de los símbolos

[Diseño previo](GAIN_PROTOCOL.md) · Datos del control (`gaincheck.json`, archivo local) · [Método para las dos mitades](GAIN_HALVES.md) · [Ajuste temporal](GAIN_PREFIX.md)

**Integridad PASS 2/2. Control de calendario FAIL 205/206.**
La serie principal no se abrió. Los dos reinicios de control son
mediciones físicas del ESP32-S3. Permanecen fuera de la selección de
la ponderación W y de la evaluación de repetibilidad de R.

## Qué muestra el control sobre los mismos símbolos

El receptor obtuvo 190 asignaciones fiables tras la calibración.
En las 190, el indicador R fue inferior a uno, de 0,10680 a 0,94772,
con mediana 0,72560. En los tres símbolos finales de cada lectura
la desviación cuadrática de las magnitudes respecto de su media
estuvo más concentrada en las componentes con menor potencia
estimada de canal. La ganancia de ecualización se calcula a partir
de esa potencia, por lo que no son variables independientes.
No identifica la fuente física de la distorsión ni la fracción de bits
erróneos. En ninguna lectura se detectó una ganancia nula en esa cola.

En las dos rutas la ecualización y las dispersiones se calcularon
antes de aplicar cualquier peso. Sobre las mismas componentes se
contaron los recortes por encima de 127 y los ceros por debajo de
uno para las dos opciones. Solo la opción programada en esa pareja
alimentó el decodificador. La primera sesión incumplió el calendario.
Se conservan sus mediciones válidas como diagnóstico y se muestra
también la segunda por separado.

| Control | Componentes | R mediana | Recortes U / W | Lecturas con recorte U / W | Ceros U / W | Nuevos / recuperados |
|---|---:|---:|---:|---:|---:|---:|
| 1, con salto | 155040 | 0,75180 | 65 / 0 | 23 / 0 | 5507 / 8185 | 3474 / 796 |
| 2, íntegro | 155040 | 0,71006 | 124 / 2 | 27 / 1 | 4994 / 7779 | 3540 / 755 |
| Ambos, descriptivo | 310080 | 0,72560 | 189 / 2 | 50 / 1 | 10501 / 15964 | 7014 / 1551 |

En las 190 lecturas medibles, W incrementó el número de ceros.
En la cola, 14 lecturas tuvieron algún recorte U y cero algún recorte
W. En 188 hubo al menos un cero nuevo dentro de la cola. La suma de
ceros de todo el bloque pasó del 3,39 % al 5,15 %. Una reducción de
los valores extremos no garantiza que los signos resultantes ayuden
a reconstruir un mensaje.

## Pilotos y símbolos en primeras lecturas

Cada fila compara las medianas de las primeras aceptadas y rechazadas
con asignación fiable de una sesión y un método. T11 mide el acierto
de la predicción en pilotos reservados del símbolo 11. D0 y D1 miden
la dispersión al principio y al final, D11 es parte de D1. C disminuye
cuando se concentra la ganancia. Se excluye de estas medianas una
primera posición W sin asignación en el reinicio 1. Los fallos de W
con datos medibles son dos lecturas individuales.

| Control y brazo | Aciertos / fallos | T11 | D0 | D1 | D11 | C | R |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 U | 20 / 4 | 0,56725 / 0,4620 | 0,37065 / 0,4435 | 0,34815 / 0,4576 | 0,3496 / 0,4392 | 0,6651 / 0,2914 | 0,78749 / 0,55862 |
| 1 W | 22 / 1 | 0,5409 / 0,3631 | 0,3890 / 0,4419 | 0,3599 / 0,4171 | 0,35275 / 0,4059 | 0,56555 / 0,7442 | 0,73005 / 0,73513 |
| 2 U | 22 / 2 | 0,6122 / 0,5004 | 0,3666 / 0,4056 | 0,3569 / 0,39585 | 0,36435 / 0,39575 | 0,57765 / 0,39525 | 0,72210 / 0,65095 |
| 2 W | 23 / 1 | 0,5314 / 0,5058 | 0,3964 / 0,5482 | 0,3548 / 0,3341 | 0,3745 / 0,3552 | 0,5345 / 0,8412 | 0,62570 / 0,93709 |

Con U las primeras fallidas tuvieron peor T11, mayor D0, D1 y D11 y
menores C y R en los dos reinicios. Cuatro de los seis fallos y nueve
de los 42 aciertos tuvieron recorte. En W el único fallo fiable del
segundo reinicio tuvo una dispersión final menor que la mediana de
las aceptadas pero una dispersión inicial muy alta. Ninguno de los dos
reinicios permite comparar entre sí sesiones del mismo modo con y sin
pérdidas. No se aplican los criterios de las ocho sesiones al control.

## Lecturas con decisión efectiva y posición temporal

| Control | Fases | Fiables de 96 | Lecturas aceptadas | Primeras U de 24 | Primeras W de 24 | Sumas válidas | Intervalos en plazo de 103 |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | 0, 4 | 95 | 88 | 20 | 22 | 4/4 | 102 |
| 2 | 2, 6 | 95 | 87 | 22 | 23 | 3/3 | 103 |

El informe por índices encuentra al menos un acierto en cada una
de las 96 parejas programadas, 48 de U y 48 de W. Al reconstruir el
tiempo con los pasos guardados se observa una diferencia importante.

En el reinicio 1, PH90 falló con asignación válida y PH91 se leyó sin
sumar. Entre ellas pasaron 28.799.898 ciclos, aproximadamente 120 ms.
El margen mínimo de despacho fue de −140.733 ciclos. No se recogieron
dos oportunidades. La siguiente lectura cayó en otro período, aunque
en la lista ocupara el puesto inmediato. En las posiciones de tiempo
transcurridas desde PH8 quedaron sin muestra las de índice 83 y 84.
El período de PH90 quedó sin lectura aceptada. No se atribuye el salto
a un cálculo particular sin medir por separado sus costes.

| Control | Tiempo entre extremos tras calibrar | Lecturas / oportunidades cronológicas | Períodos de 80 ms cubiertos | Racha máxima sin aceptación |
|---|---:|---:|---:|---:|
| 1 | 3,879986 s | 88/98 | 48/49 | 3 |
| 2 | 3,799985 s | 87/96 | 48/48 | 2 |
| Total de tramos separados | — | 175/194 | 96/97 | 3 |

Se agrega una posición por cada dos pasos. Los huecos se marcan
como oportunidades perdidas y no se les imputan símbolos ni calidad.
Los extremos de los dos reinicios nunca se unen. De los 19 huecos
de aceptación, dos son ausencias temporales, dos carecen de asignación
y 15 fallaron con asignación. Quedaron 416/416 Y1, 192/192 G1, 208
inspecciones de cada subtrama y ocho sondeos técnicamente íntegros.

Los 48 grupos de dos parejas consecutivas con brazos opuestos
tuvieron 40 aciertos iniciales en ambos brazos, dos solo en U,
cinco solo en W y uno en ninguno. De los siete discordantes,
seis fueron comparables. En los cinco favorables a W, W tenía
menor dispersión L antes de aplicar el peso y en cuatro mayor T11.
En el único favorable a U con ambas medidas disponibles, W tenía
menor L y mayor T11. La diferencia de primeras lecturas de 42 a 45
sobre 48 no aísla el efecto del peso. Los grupos del control no
se cuentan en el contraste prospectivo de GAIN_HALVES.

## Reproducción y límites

El lector técnico devuelve código 2 por el calendario. La herramienta
de calidad conserva el veto del primer reinicio e informa el segundo.
Para el diagnóstico adicional del primero se comprobó la integridad
de sus dos rondas y se separó la cadencia con la misma función de
validación de la herramienta. No se le dio admisión.

~~~text
python -B gain_firmware_test.py $Stage --asan
python -B gain_metrics.py --self-test
python -B gain_quality.py --self-test
python -B gain_metrics.py gaincheck.json
python -B gain_quality.py gaincheck.json
~~~

La referencia de PC y la aritmética de la prueba se compararon para
360 calibraciones y 360 mediciones. Cada recorrido evaluó 748.512
componentes. Una discrepancia de último bit en el oráculo de PC bajo
AddressSanitizer de 32 bits desapareció al hacer explícito el redondeo
a float32 de cada operación de referencia. La potencia de un par había
salido 2,5260736942 en el oráculo frente a 2,5260739326 en el
firmware y en el cálculo separado con redondeo por operación.
Las tolerancias y el firmware no cambiaron. Las dos arquitecturas de
MSVC reprodujeron U y W, 5800 Y1 y 1536 G1, con y sin AddressSanitizer.
Pasaron 25 controles de lectura y 19 de análisis, también con Python
optimizado. Esta comprobación de software es independiente del
recuento de radio.

La aplicación procede de las fuentes locales DUAL y el generador de
ANGLE, con medidas y lógica de ponderación en GAIN. La referencia
conceptual de srsRAN se identifica en [GAIN_HISTORY](GAIN_HISTORY.md).
Se mantuvieron las funciones de radio de solo recepción y las
comprobaciones del enlace. Se verificaron las siete secciones del ELF
y se comprobó la imagen de aplicación escrita en la placa a partir
de 0x10000. Las salvas de GPS y recuperación de MicroCore permanecen
intactas. La consulta de eventos de Monogoto desde las 09:14:21 hasta
las 09:15:02 UTC del 26 de diciembre de 2026 devolvió cero eventos,
cero bytes y sin sesión de datos. Este ensayo de difusión pública
no intentó una conexión celular.

| Artefacto | SHA-256 |
|---|---|
| Protocolo | `24DA6EAC890D1B6341659BD36DCEE5E6A1FF57B9D37F625E80B8A6E635CCE93D` |
| app_main.c | `2383991C4CD931FAEC6E45F5467456D4BA0D138CA8BC36E88F2EBFEABCD5D62D` |
| dl_rar.c | `E34475CD45630193148C123874C6ECE70194C6CB2AE5EC462C0388EF4B9D2FD9` |
| gain.elf | `918A54CCF22320574B65978EDB2D24C0F4EDD8753C44DCEE077A22BEFAA8135F` |
| gain.bin | `F09479FB92AE3F04D37F544E83CEA6EA7B0CDEAC95716FEB2A3997E71A946333` |
| gaincheck.json | `E3BEDC03583225E4CC2CE7B1C217A33BB5BB23F0715A7C4C93B5A0ADF9B41875` |


## Dictamen independiente

Sol D comprobó las dos rondas completas, los siete usos válidos de
suma, los denominadores y las tablas de medidas cronológicas y por
índice. Reprodujo los 1.641 y 740 cruces históricos y las cifras de
recorte y de ajuste del prefijo. Verificó las siete secciones de la
imagen y el origen de las referencias usadas. La aplicación mantiene
una ruta solo receptora. La biblioteca física de Espressif conserva
funciones genéricas de calibración. No se midieron emisiones con
instrumentación externa. Integridad aprobada, calendario fallido,
selección de W y asociación de R sin evaluar.
