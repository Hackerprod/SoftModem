# Actualización del canal con pilotos posteriores

[Protocolo previo](LATE_PROTOCOL.md) · Registro de placa (`late.json`, archivo local) · [Recuento](late_metrics.py)

El filtro de [REUSE](REUSE_RESULTS.md) mejoró la forma de los símbolos
en las dos mitades. Este ensayo separa ese efecto del que produce volver
a estimar el canal unos símbolos después. Se usa únicamente la recepción
de señalización pública en la misma placa. REUSE continúa sin aprobar su
control. El ensayo nuevo conserva ese veto y cambia la pregunta.

## Qué compara la placa

A conserva los cuatro canales tempranos filtrados. B arranca con ellos y
actualiza los puertos 0 y 1 en el símbolo 4 y los puertos 2 y 3 en el
símbolo 8. Se usa la posición real de los pilotos, que cambia entre esos
símbolos y los primeros. La [especificación de las referencias LTE,
apartado 6.10.1.2](https://www.etsi.org/deliver/etsi_TS/136200_136299/136211/16.08.00_60/ts_136211v160800p.pdf#page=146)
describe la asignación. Se mantiene separada la medición de giro que
gobierna el seguimiento.

- T01 mide la concordancia de cada predicción con el símbolo 7, que
  queda fuera del ajuste.
- T23 usa pilotos del símbolo 8 reservados antes de la actualización de
  sus puertos. Se comparan ambos métodos con los mismos pilotos. Son
  referencias del mismo símbolo y comparten las condiciones de recepción.
- D0 y D1 miden la dispersión de los símbolos después de ecualizar, antes
  de cuantificar y combinar. Una medida menor implica menor dispersión.
  Estas medidas por sí solas no detectan todos los giros de cuadrante.
- La primera lectura no incluye la suma de intentos. Una pareja cuenta
  como válida si hay al menos un SIB1 aceptado con todos los controles.

Las dos variantes se evalúan sobre las mismas muestras para medir la
calidad. La lectura se alterna por parejas. El inicio de cada pareja
también determina qué paridad de pilotos se reserva. Dado que la paridad
coincide sistemáticamente con el cambio de rama dentro de cada serie,
su desglose es descriptivo. No se atribuye un efecto causal a la paridad.


## Resultados de las mismas asignaciones

Las diferencias de la tabla son medianas de B menos A calculadas por
asignación, sin condicionar a que el mensaje se leyera. Se excluyen del
cruce los ocho instantes de calibración por reinicio. D0 y D1 mejoran
al disminuir. T01 y T23 mejoran al aumentar.

| Reinicio | Asignaciones | ΔD0 | ΔD1 | ΔT01 | ΔT23 | Parejas A / B, cada uno de 22 | Lecturas A / B, cada uno de 44 |
|---|---:|---:|---:|---:|---:|---:|---:|
|1|88|−0,00170|−0,01210|+0,05620|+0,01720|21 / 22|32 / 39|
|2|82|−0,00045|−0,01420|+0,04670|+0,00870|19 / 22|21 / 31|
|3|86|−0,00225|−0,02360|+0,06425|+0,01020|21 / 22|38 / 43|
|4|86|−0,00455|−0,01670|+0,03985|+0,02275|22 / 22|37 / 41|
|5|87|+0,00090|−0,00350|+0,04330|+0,04870|21 / 22|30 / 38|
|6|88|−0,00590|−0,01995|+0,03225|−0,03640|22 / 22|39 / 43|
|7|84|+0,00090|−0,01570|+0,03450|+0,04085|22 / 21|31 / 31|
|8|85|−0,00340|−0,01800|+0,06440|−0,01300|21 / 22|36 / 41|
|Total o mediana agrupada|686|−0,00260|−0,01630|+0,04590|+0,01075|169 / 175|264 / 307|

En cada una de las 686 asignaciones hubo 22 actualizaciones de los
puertos 0 y 1, 20 de los puertos 2 y 3 y 10 contrastes sobre pilotos
reservados. T01 mejoró en 541 asignaciones y T23 en 384. D0 mejoró en
399 y D1 en 453. Las cuatro medidas mejoraron juntas en 146 asignaciones.
Los cambios medianos conjuntos por reinicio fueron favorables en 4/8.
D1 y T01 mejoraron en 8/8. Para T23 la diferencia mediana por paridad
fue +0,02060 en 342 asignaciones y +0,00355 en 344. Las tres medidas
anteriores de filtrado temprano frente a pilotos crudos mejoraron
conjuntamente en 8/8 reinicios, un contraste distinto del de esta tabla.

## Primeras lecturas comparables

| Variante y resultado | Casos | D0 | D1 | T01 | T23 | F01 sin filtrar | F23 sin filtrar |
|---|---:|---:|---:|---:|---:|---:|---:|
| A válida |124|0,36895|0,36050|0,47250|0,65230|0,39365|0,50475|
| A fallida |45|0,40570|0,40950|0,37950|0,55860|0,35450|0,40680|
| B válida |141|0,37260|0,35100|0,49730|0,67260|0,37170|0,49290|
| B fallida |32|0,43205|0,40190|0,42975|0,57845|0,34285|0,39010|

Sin asignación quedaron 7 primeras oportunidades de A y 3 de B. Se
cuentan en el denominador de 176 por brazo. Comparando un acierto y un
fallo de la misma sesión, brazo, fase, redundancia y geometría de recursos,
las seis columnas de calidad dieron en ese orden 483, 488, 434, 371,5,
402 y 409 puntos sobre 613 en A y 381, 341, 289, 308, 276 y 268 sobre
470 en B. El empate vale medio punto. Las comparaciones comparten datos.

## Controles y decisión

Las 64 oportunidades iniciales dieron 61 asignaciones y 21 lecturas. En
las 352 oportunidades de cada variante se obtuvieron 341 asignaciones de
A y 345 de B. Hubo 41 lecturas válidas de 43 sumas en A y 32 de 32 en B.
Los controles de sincronización y las 768 comprobaciones de cada una
de SF5 y SF6 se completaron sin alertas. En la fase principal hubo pico
suficiente en 8/8 sondeos iniciales de SF0 y en 0/8 de SF5. La lectura
de SIB1 se hizo en SF5 usando la referencia de tiempo adquirida.

**FAIL de selección.** Los cuatro indicadores coincidieron en 4/8
reinicios frente a los cinco exigidos. La mejora fue de 6 parejas
frente a 18, con cinco victorias. Con 169 aciertos de A, el máximo
incremento posible era siete. Se conserva el criterio previo. Hubo
759/760 intervalos nominales. En el cuarto reinicio, entre las posiciones
29 y 30, el margen fue −231,02 µs y el intervalo 119,9996 ms. No se
combinó a través del salto. No se ejecutó LATEHOLD. La comprobación de
Monogoto no mostró eventos nuevos ni sesión de datos.

~~~text
python -B late_host.py late.json
python -B late_metrics.py late.json
~~~

El segundo comando sale con código 2 cuando no se alcanza la selección.


Sol D confirmó **PASS de integridad y FAIL de promoción**. De 128
lecturas de PBCH resultaron válidas 127 y se confirmaron 63 de 64
comprobaciones. Hubo 747 asignaciones y 592 lecturas válidas en las
768 oportunidades contando la calibración. La reconstrucción de las
dos fuentes del ensayo, los identificadores de imagen y el inventario
de símbolos coincidieron. No hay una medición independiente de la
señal física original fuera de la placa.


## Qué queda por separar

Al reagrupar las 686 observaciones por el signo de cada cambio de
coherencia se obtiene la siguiente comparación exploratoria.

| T01 mejora | T23 mejora | Casos | D1 baja | Cambio mediano en D1 |
|---|---|---:|---:|---:|
| No | No |57|33|−0,01000|
| No | Sí |88|55|−0,01385|
| Sí | No |245|163|−0,01470|
| Sí | Sí |296|202|−0,02125|

No hubo empates de T01 ni de T23. Que D1 disminuya incluso cuando
ambas coherencias empeoran impide usar su signo como regla de selección
automática. Esta tabla agrupa resultados observados después de actualizar
ambos canales. Para separar la contribución de cada grupo hacen falta
intervenciones independientes sobre los puertos.
