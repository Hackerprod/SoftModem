# LEAD · ¿Se observa el deterioro una lectura antes de la pérdida?

[Informes de pilotos](PILOTOS-RECEPCION.md) · [Resultados anteriores](SEVEN_RESULTS.md) · [Análisis](lead_quality.py) · [Pruebas](lead_quality_test.py)

**La dispersión de los símbolos tiende a aumentar en la propia lectura
fallida. No se encontró una advertencia consistente en la anterior.**
Los datos proceden de muestras físicas ya medidas en el ESP32-S3.
No se volvió a utilizar la radio. No se adoptó ningún umbral.

## Contraste entre reinicios

TIDE, BUOY y PRISM compararon dos inicios de lectura con los mismos
símbolos. En la ruta A, sin detección de prefijo se usa el inicio
nominal. En la ruta B se retiene el desplazamiento de la última
detección disponible desde PH8. La A del control SEVEN C2 corresponde
a este último método. Se analiza aparte. El segundo recorrido de
SEVEN, que interviene en s7, queda fuera de LEAD.

| Serie | Ruta | Agotamientos | Tras acierto | Con contraparte | Aciertos de control | Estratos mixtos | Reinicios informativos de los admitidos |
|---|---|---:|---:|---:|---:|---:|---:|
| TIDE | A | 23/560 | 13 | 9 | 11 | 6 | 2/7 |
| TIDE | B | 1/560 | 1 | 0 | 0 | 0 | 0/7 |
| BUOY | A | 43/400 | 16 | 11 | 8 | 6 | 2/5 |
| BUOY | B | 4/400 | 1 | 1 | 2 | 1 | 1/5 |
| PRISM | A | 78/320 | 34 | 14 | 21 | 11 | 4/4 |
| PRISM | B | 34/320 | 24 | 22 | 23 | 16 | 3/4 |
| SEVEN C2 separado | A | 15/80 | 5 | 5 | 17 | 4 | 1/1 |

Hubo 16/24 reinicios principales admitidos. Se conservaron los vetos
TIDE B1, BUOY A2, B1 y B4, PRISM A1, B1, B2 y B4. En SEVEN se
conservó el primer control vetado y el segundo íntegro. Las ausencias
de asignación y los controles se mantienen en los informes originales.

En la ruta B histórica, de 39 agotamientos, cuatro tenían una
identidad justo antes, siete seguían a otro agotamiento y dos seguían
a una ausencia de asignación. De los 26 tras un acierto, tres carecían
de control comparable. Hubo 23 contrastables con 25 controles en
17 estratos de cuatro reinicios. En A los 144 agotamientos se
repartieron en 20 tras identidad, 55 tras otro agotamiento, seis
tras ausencia y 63 tras acierto. De estos últimos, 34 se pudieron
contrastar con 40 controles en 23 estratos de ocho reinicios.

## Diferencias en los grupos comparables

Cada cifra es la diferencia entre las transiciones que terminan en
agotamiento y las que terminan en acierto. Se resta la mediana de
las segundas de la de las primeras en cada estrato y se promedian los
estratos con igual peso dentro del reinicio. «Previo» se refiere al
mensaje anterior, aceptado en ambos conjuntos. «Actual» se refiere a
la oportunidad que los distingue. Los signos negativos de T01 y
positivos de D0 o D1 corresponden a peor calidad en el grupo que falla.

| Sesión | Ruta | Agotamientos | Tras acierto | Comparables | Controles | Grupos | T01 previo | T01 actual | D0 previo | D0 actual | D1 previo | D1 actual |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BUOY A1 | A | 16 | 7 | 4 | 4 | 3 | +0,06608 | +0,03018 | +0,01027 | +0,03042 | +0,07465 | +0,02520 |
| BUOY B3 | A | 25 | 9 | 7 | 4 | 3 | +0,09345 | -0,11903 | +0,01423 | +0,08647 | +0,01068 | +0,02898 |
| PRISM A2 | A | 38 | 14 | 4 | 3 | 2 | -0,03705 | +0,03690 | +0,01955 | -0,02753 | -0,02050 | +0,01777 |
| PRISM A3 | A | 11 | 4 | 3 | 4 | 3 | -0,05775 | -0,15047 | -0,04472 | +0,01672 | +0,10195 | +0,05432 |
| PRISM A4 | A | 25 | 14 | 5 | 8 | 4 | +0,04520 | -0,02127 | +0,00106 | +0,03554 | -0,01254 | +0,04625 |
| PRISM B3 | A | 4 | 2 | 2 | 6 | 2 | -0,02895 | -0,16170 | +0,02510 | +0,10010 | +0,03100 | +0,11065 |
| TIDE A4 | A | 1 | 1 | 1 | 2 | 1 | +0,19180 | -0,37810 | -0,01085 | +0,07165 | +0,03435 | +0,13670 |
| TIDE B3 | A | 21 | 11 | 8 | 9 | 5 | +0,07069 | -0,14813 | -0,01010 | +0,12418 | -0,01529 | -0,00320 |
| BUOY B3 | B | 1 | 1 | 1 | 2 | 1 | -0,01645 | -0,10515 | +0,00975 | +0,07485 | -0,02875 | +0,08245 |
| PRISM A2 | B | 9 | 8 | 7 | 10 | 7 | -0,06761 | -0,09063 | +0,03121 | +0,02886 | +0,04486 | +0,01111 |
| PRISM A3 | B | 14 | 7 | 6 | 6 | 5 | -0,04803 | -0,09212 | -0,02967 | +0,00136 | +0,05717 | +0,02414 |
| PRISM A4 | B | 10 | 9 | 9 | 7 | 4 | -0,04279 | -0,13240 | -0,00310 | +0,08301 | -0,03646 | +0,06706 |
| SEVEN C2 | A | 15 | 5 | 5 | 17 | 4 | +0,09079 | +0,12068 | +0,06204 | -0,01418 | +0,06209 | +0,04080 |

Con inicio retenido B, D0 aumentó en la lectura que falló en 4/4
reinicios y en la anterior en 2/4. En A las cifras fueron 7/8 y
5/8. El piloto T01 de la lectura previa parecía más débil en 4/4
de B. En el control SEVEN C2 se invirtió la dirección de T01 y la
del D0 actual. El control aporta solo un reinicio y cinco fallos con
contraparte. La concentración de 22 de los 23 fallos comparables de
B en PRISM limita aún más la generalización. Las dos rutas comparten
muestras y no se cuentan como reinicios independientes.

## Cómo se controló el sesgo de selección

* Se volvieron a ejecutar las validaciones de los archivos de origen.
  Cada reinicio conservó 96 posiciones tras calibrar y 80 comparaciones.
  Antes de descartar identidades había 95 transiciones por reinicio,
  1.520 en los 16 principales. Se excluyeron 368 con identidad en
  algún extremo. Nunca se saltó una posición para fabricar un par.
* Para cada ruta se exigió un acierto en la posición anterior y una
  asignación en la actual. Se compararon únicamente transiciones del
  mismo reinicio con igual geometría de asignación, fase y RV, estado
  de prefijo, orden y paridad en ambos extremos.
* Los pasos reales se verificaron con las marcas de la placa, a
  240 MHz. El intervalo programado fue de seis pasos. Todas las
  transiciones principales abarcaron 28.799.847 a 28.799.931 ciclos.
  En los estratos mixtos abarcaron 28.799.852 a 28.799.931 ciclos.
  En el control posterior, 28.799.883 a 28.799.940 y 28.799.885 a
  28.799.940, respectivamente. Son cerca de 120 ms. No se midieron
  las oportunidades intermedias a 40 ms.
* D0 incluye los símbolos de datos anteriores a s7. D11 es parte de
  D1. T01, T23 y T11 se obtienen en s7, s8 y s11. No permiten medir
  cómo se comportaron los pilotos de la primera región antes de s4.
  La fase y la redundancia no se pueden separar con estos datos.
* El análisis usa fracciones exactas, con redondeo solo al presentar.
  El programa imprime también T23, T11, D11, L y los contrastes
  D0 menos D1 y D0 menos D11 calculados por posición. Los intervalos
  que imprime por sesión incluyen los vecinos con identidad.

Astra propuso el contraste, Sol B lo aprobó para descripción y Luna
implementó el lector. Sol D reprodujo las 18 métricas de las 13 filas
informativas. Se cotejó además el resultado directamente en los
paquetes de las dos rutas y se verificaron las cuatro pruebas unitarias.

~~~powershell
python -B -m unittest lead_quality_test
python -B lead_quality.py
~~~

El primer comando funciona sin registros de la placa. El segundo
requiere el archivo histórico local. El siguiente contraste
[EARLY](EARLY_PROTOCOL.md) aísla la región anterior a s4 sin
utilizar las medidas de calidad para aceptar mensajes.
