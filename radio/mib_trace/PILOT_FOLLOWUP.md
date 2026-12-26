# Calidad observada en las series con corrección de giro

[Medición inicial](QUALITY_RESULTS.md) · [Protocolo de calidad](QUALITY_PROTOCOL.md)

Este análisis es retrospectivo. Tras los ocho instantes de calibración
se compara la primera lectura de cada pareja con otras primeras lecturas
del mismo reinicio, brazo, asignación, fase y versión de redundancia. Se
exigen asignación de confianza y mediciones válidas. Se excluye el estrato
si carece de los dos desenlaces. En POWER se estratifica por PWR y en las
otras series por ANCH. No se mezclan decisiones con y sin combinación.

La tabla cuenta reinicios en que la métrica ordenó un acierto mejor que un
fallo en al menos 60 % de las comparaciones de su estrato, con medio punto
para empates. La predicción usa D0 y D1 menores o F01, F23 y T01 mayores.
Los reinicios que carecieron de evidencia para comparar se mantienen en
el total, sin votar.

| Serie | Comparables / previstos | Aciertos | Fallos | D0 | D1 | F01 | F23 | T01 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ANCHOR |8/8|129|107|8|6|4|5|5|
| HOLD |4/4|16|167|4|4|2|4|0|
| FOLLOW |7/8|74|208|7|7|4|6|1|
| FOLLOW repetición |8/8|69|262|7|7|4|7|5|
| TRACKED |4/4|35|147|4|3|1|4|0|
| POWER |6/8|53|168|2|4|3|5|2|
| Total |37/40|376|1.059|32|31|18|31|13|

En este conjunto la dispersión inicial de los símbolos y la coherencia
de los pilotos de los puertos 2 y 3 son pistas recurrentes. Los resultados
de POWER también ilustran que cambia la asociación según el procesamiento.
Las mediciones comparten condiciones y contienen dependencia temporal.
Las tablas no establecen un umbral de descarte ni modifican el dictamen
de las dos series de calidad iniciales.

| Serie | D0 mediana, aciertos y fallos | F23 mediana, aciertos y fallos |
|---|---:|---:|
| ANCHOR |0,3707 / 0,4154|0,5760 / 0,5274|
| HOLD |0,39055 / 0,4189|0,5163 / 0,4257|
| FOLLOW |0,3970 / 0,43245|0,55375 / 0,4550|
| FOLLOW repetición |0,3877 / 0,42105|0,5226 / 0,4294|
| TRACKED |0,3881 / 0,4252|0,4666 / 0,4134|
| POWER |0,4011 / 0,42385|0,4818 / 0,42195|


Se puede reproducir con `python -B pilot_followup.py`. En la salida,
las magnitudes vienen en diezmilésimas y el ángulo firmado en
milirradianes. El script valida cada archivo con su propia imagen,
horario y reglas de integridad antes de comparar los registros.
