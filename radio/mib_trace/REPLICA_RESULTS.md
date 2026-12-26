# Concordancia entre componentes repetidas de SIB1

[Plan previo](REPLICA_PROTOCOL.md) · Mediciones (`replica.json`, archivo local) · [Recuento](replica_metrics.py)

El receptor comparó las dos observaciones de cada posición repetida de la
memoria circular de LTE. Se corrigió el signo de aleatorización y se
midió antes de cuantificar, combinar o decodificar. Los dos tratamientos
usan las mismas observaciones. El principio de selección circular se
describe en [3GPP TS 36.212, apartado 5.1.4.1.2](https://www.etsi.org/deliver/etsi_ts/136200_136299/136212/14.13.00_60/ts_136212v141300p.pdf).
El código comprueba el índice real en la placa. No se conservan las
componentes, los identificadores ni los mensajes originales.

Las 720 asignaciones presentaron 1.632 componentes y 972 índices útiles
distintos. Hubo 660 repeticiones en cada una. Las 661 asignaciones
posteriores a la calibración aportaron 436.260 pares por tratamiento.
Son observaciones relacionadas dentro de ocho reinicios.

| Indicador por asignación | A, mediana | B, mediana | Mediana de B menos A |
|---|---:|---:|---:|
| Correlación con signo |0,2289|0,3174|+0,0770|
| Energía de contradicciones |0,3460|0,2947|−0,0477|
| Proporción de signos opuestos, sin ceros |37,12 %|33,03 %|−3,94 puntos|
| Dispersión inicial |0,4086|0,3758|−0,0293|
| Dispersión final |0,4073|0,3786|−0,0269|
| Coherencia temporal de pilotos 0 y 1 |0,3602|0,4481|+0,0829|

En 522/661 asignaciones mejoraron simultáneamente los tres indicadores
de concordancia. En 465/661 mejoraron simultáneamente las dispersiones y
la coherencia. Se excluyeron 248 y 156 pares con cero de los denominadores
de signos. Quedaron 163.241 contradicciones entre 436.012 pares y 146.234
entre 436.104. Las proporciones agregadas difieren de las medianas de la tabla.

## Primeras lecturas, sin combinar

| Rama y resultado | n | Correlación | Proporción con signos opuestos | D0 | D1 | T01 | F23 |
|---|---:|---:|---:|---:|---:|---:|---:|
| A válida |36|0,32535|32,88 %|0,38975|0,3727|0,4082|0,50495|
| A fallida |128|0,18515|39,09 %|0,41375|0,41665|0,3275|0,4231|
| B válida |101|0,3864|29,85 %|0,3562|0,3594|0,4824|0,4985|
| B fallida |61|0,1968|38,33 %|0,4045|0,4017|0,4095|0,3963|

La primera tabla usa las dos ecualizaciones por captura. Esta segunda
clasifica solo la rama que entró al decodificador. Las cifras son
medianas, sin un umbral para descartar observaciones.

| Reinicio | Asignaciones | Parejas A y B /22 | Aciertos y fallos comparables | Comparaciones | AUC de correlación | Saltos |
|---|---:|---:|---:|---:|---:|---:|
|1|84|13 y 19|12 y 28|160|0,9750|3|
|2|81|18 y 20|19 y 21|150|0,9667|0|
|3|82|21 y 20|22 y 21|210|0,9952|0|
|4|85|18 y 19|13 y 30|150|0,9400|1|
|5|85|22 y 22|29 y 13|157|0,9363|0|
|6|83|17 y 19|12 y 29|119|0,9412|2|
|7|77|8 y 7|4 y 13|52|0,9808|15|
|8|84|20 y 21|26 y 14|110|0,9455|1|

Las comparaciones dentro de cada estrato usaron 137 primeras lecturas
válidas y 169 fallidas. Veinte fallidas sin un acierto comparable quedaron
fuera de la AUC. El indicador ordenó bien aciertos y fallos, con 1.108
comparaciones en total. La señal ya forma parte de lo que decodifica el
receptor. La AUC no es una tasa de aceptación ni equivale a exactitud
de clasificación futura. El signo puede ser incorrecto en ambas copias.
Las repeticiones cambian de grupo de puertos y de momento de recepción.
La medición no separa ambas causas.

## Dictamen

La mejora conjunta y la asociación de las primeras lecturas aparecieron
en los ocho reinicios. La lectura de SIB1 pasó de 137 a 147 parejas sobre
176 por brazo y de 153 a 215 mensajes sobre 352. SF0 volvió a confirmar
la referencia secundaria en ocho sondeos de ocho y SF5 en ninguno, con
pico primario suficiente en uno.

**FAIL de confirmación con continuidad.** Hubo 738/760 intervalos
nominales y 22 saltos a seis pasos. Ninguna medición fue inválida.
La diferencia de diez parejas tampoco alcanzó el requisito de 18.
Se conserva la medición como diagnóstico. Sin eventos nuevos de Monogoto
ni conexión celular de datos.

~~~text
python -B replica_host.py replica.json
python -B replica_metrics.py replica.json
~~~

Sol D verificó los recuentos y 1.065 ordenaciones favorables de 1.108
comparaciones sin empates. Hubo once saltos dentro de una pareja y once
en el límite entre parejas, incluido el fin de la calibración. No se
combinó ninguna pareja atravesando un salto. Los datos no demuestran
que la medición sea la causa única. No se guardaron muestras para
reconstruir las correlaciones individuales fuera del receptor.
La media muestra solo añadió un pico de SF5 en la sexta sesión y tampoco
confirmó la referencia secundaria en esa mitad.
