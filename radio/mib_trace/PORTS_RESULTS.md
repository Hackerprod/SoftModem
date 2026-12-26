# Qué cambia al renovar cada grupo de pilotos

[Protocolo antes de medir](PORTS_PROTOCOL.md) · Datos de la placa (`ports.json`, archivo local) · [Análisis](ports_metrics.py)

Se separaron dos decisiones del ensayo [LATE](LATE_RESULTS.md). El
primer dígito indica si se renueva la estimación de los puertos 0 y 1
en el símbolo 4. El segundo indica si se renueva la de los puertos 2 y
3 en el símbolo 8. Las cuatro variantes parten del mismo filtrado
temprano y seguimiento de fase. Cada grupo se evalúa con referencias
que no entran en su propio ajuste.

| Variante | Puertos actualizados | Primera mitad esperada |
|---|---|---|
| 00 | Ninguno | Idéntica al control |
| 10 | 0 y 1 | Puede cambiar a partir del símbolo 4 |
| 01 | 2 y 3 | Idéntica al control |
| 11 | Ambos grupos | Puede cambiar a partir del símbolo 4 |

En cada asignación se calculó la dispersión al usar la variante
programada y al conservar la estimación temprana sobre los mismos
símbolos. Solo la variante programada alimentó el decodificador. Tanto
el orden como el piloto que se reserva variaron según el calendario
previo. Cada reinicio asigna 11 parejas a cada variante. Las primeras
lecturas se comparan entre turnos. Una segunda lectura puede incorporar
información de la primera y figura por separado. La segunda mitad D1
incluye el símbolo 7, anterior a la actualización de los puertos 2 y 3.


## Cobertura

Se ejecutaron ocho reinicios, con 88 primeras lecturas previstas por
variante. La quinta sesión dejó una línea de telemetría SMT sin poder
interpretar. Se recibieron 38 filas de ese grupo y ninguna PORT. Se
conserva el archivo incompleto y sus 96 filas PH separadas. Sus dos
saltos de calendario se observan en PH. Falta la información necesaria
para verificar las máscaras y el cierre de esa sesión. No se puede
atribuir la pérdida del registro al receptor, al cable o al host.

En los siete reinicios íntegros hubo 672 capturas, 631 asignaciones y
380 SIB1 válidos, 18 de ellos en calibración. De 665 intervalos, 660 se
mantuvieron en dos pasos. Las dos fases del sondeo quedaron limpias en
los siete reinicios, sin veto del control SF6. Se observaron 577
asignaciones después de calibrar. En las 149 del control ambas
dispersiones coincidieron con la referencia. También coincidió D0 en
las 143 asignaciones con solo los puertos 2 y 3 actualizados.

| Reinicio | Primeras 00 | 10 | 01 | 11 | Parejas válidas 00, 10, 01 y 11 |
|---|---:|---:|---:|---:|---|
|1|3|11|6|8|10, 11, 11, 9|
|2|4|7|7|6|10, 11, 11, 10|
|3|7|8|9|9|11, 10, 10, 11|
|4|4|4|0|4|8, 10, 9, 11|
|5|—|—|—|—|Registro parcial|
|6|5|7|4|6|8, 11, 8, 8|
|7|1|1|1|1|9, 8, 7, 8|
|8|5|6|7|5|10, 11, 10, 10|
|Total verificable por 77|29|44|34|39|66, 72, 66, 67|

El contraste directo 10 frente a 00 conserva una ventaja de al menos
cuatro primeras lecturas incluso si 00 hubiera acertado las once
faltantes y 10 hubiera perdido todas. No se puede deducir una ventaja
similar frente a 11. Los efectos factoriales sobre las primeras lecturas
de los siete reinicios fueron +12,99 puntos porcentuales para el primer
grupo, 0 para el segundo y −12,99 para la interacción. Los extremos
posibles al incluir las once incógnitas de cada brazo en las 88
programadas son de −1,14 a +23,86 puntos, de −12,5 a +12,5 y de
−36,36 a +13,64 respectivamente. Son límites por falta de registros,
no intervalos de confianza.

## Distorsión y referencia reservada

| Variante | Asignaciones | Cambio D0 | Cambio D1 | Cambio T01 aplicado | Cambio T23 aplicado | Victorias de calidad | Victorias en primera lectura frente a 00 |
|---|---:|---:|---:|---:|---:|---:|---:|
|00|149|0|0|—|—|—|—|
|10|140|−0,00105|−0,00540|+0,04885|—|5|5|
|01|143|0|−0,00380|—|+0,03340|3|4|
|11|145|−0,00010|−0,01180|+0,04570|+0,03470|3|4|

Son medianas de cambios emparejados por asignación. Los guiones marcan
una predicción calculada para diagnóstico, sin aplicar la actualización.
La variante que más redujo la dispersión final mediana fue 11. La que
más primeras lecturas válidas consiguió fue 10. Esta diferencia es una
razón para mantener las dos medidas independientes.

| Variante | Primera válida / fallida con asignación | D0 válida / fallida | D1 válida / fallida | T01 válida / fallida | T23 válida / fallida |
|---|---|---|---|---|---|
|00|29 / 45|0,3736 / 0,4244|0,3698 / 0,4300|0,4729 / 0,4018|0,6827 / 0,5662|
|10|44 / 28|0,38145 / 0,41670|0,36110 / 0,40245|0,47375 / 0,44755|0,63095 / 0,52365|
|01|34 / 39|0,37785 / 0,42240|0,37245 / 0,42020|0,47405 / 0,36600|0,68495 / 0,56610|
|11|39 / 33|0,3713 / 0,4235|0,3565 / 0,4076|0,4822 / 0,4159|0,6616 / 0,5201|

### Primeras válidas por modo y paridad, sobre posiciones verificables

| Variante | Modo 2, paridad 0 | Modo 2, paridad 1 | Modo 3, paridad 0 | Modo 3, paridad 1 |
|---|---:|---:|---:|---:|
|00|3/15|8/18|9/24|9/20|
|10|9/16|11/17|9/22|15/22|
|01|10/18|6/15|9/20|9/24|
|11|9/17|9/16|10/22|11/22|

**Sin nominación.** La pérdida de una sesión y los intervalos omitidos
impiden cumplir los controles. No se sustituyó la quinta sesión. No se
evalúa promoción. Monogoto no registró eventos nuevos ni sesión de datos.

~~~text
python -B ports_host.py ports.json
python -B ports_metrics.py ports.json
~~~

El informe de captura indica el registro incompleto. El segundo comando
sale con código 2 si no hay ningún candidato nominado.


Sol D reprodujo las dos fuentes y las huellas de imagen. Verificó en una
auditoría independiente las 5.770 comparaciones reservadas, los controles
de identidad y los recuentos anteriores. **FAIL de integridad de la
serie y de cadencia.** El fragmento de la quinta sesión informa de 92
asignaciones y 35 aceptaciones brutas, sin la evidencia de cierre. Si se
incluyen solo los tiempos PH de todos los fragmentos se observan
753/760 intervalos de dos pasos y siete de seis pasos. No se infieren
tratamientos aplicados ni aciertos verificables de los fragmentos.


Según Sol D, al restar las primeras lecturas de las parejas válidas
se recuperaron 37, 28, 32 y 28 parejas en su segunda oportunidad. De
ellas 36, 25, 30 y 26 usaron combinación. La ventaja de 10 frente a
00 en parejas completas sobre los ocho reinicios previstos podría
estar entre −5 y +17. La pérdida de la quinta sesión rompió el
equilibrio exacto de orden y paridad del plan de ocho.
