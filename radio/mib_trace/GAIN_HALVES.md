# Las dos mitades de la lectura

[Comparación anterior de los pilotos](PILOT_CHANGES.md) · [Protocolo de GAIN](GAIN_PROTOCOL.md)

## Pregunta

¿Se concentra la diferencia entre las primeras lecturas aceptadas y
fallidas en una parte del bloque, o conviene considerar las dos? D0
mide la primera mitad y D1 la segunda, que incluye D11. Se comparan
con los pilotos reservados T01, T23 y T11. La combinación no añade D11
porque duplicaría parte de la información.

Si X representa el valor absoluto de las componentes ecualizadas, μ
su media y q la media de sus cuadrados, D = 1 − μ²/q. Calcular la
media de las dos dispersiones en proporción al número de componentes
de cada mitad. Se conserva la escala entera original y se compara
por producto cruzado, sin volver a redondear.

~~~text
L = (n0 D0 + n1 D1) / (n0 + n1)
~~~

L es una cota inferior de la dispersión calculada sobre todas las
componentes juntas, antes de redondear D0 y D1. Escribiendo w como
la proporción de componentes en la primera mitad, la desigualdad de
Cauchy y Schwarz da

~~~text
(w μ0 + (1−w) μ1)² ≤ (w q0 + (1−w) q1) (w μ0²/q0 + (1−w) μ1²/q1).
~~~

La escala de las dos mitades se cancela por separado en L. Para
reconstruir la dispersión total exacta faltan las energías relativas.
Tampoco se dispone de signos transmitidos de referencia para evaluar
el error de cada componente en estos archivos.

## Histórico, antes de la serie GAIN

Se releyeron ambas copias de Y1, sus CRC y sus decisiones en las
mismas sesiones de [PILOT_CHANGES](PILOT_CHANGES.md) con B temporal
aplicado y en los siete reinicios principales admitidos de ANGLE.
En SCRATCH se excluyó el sexto, en BALANCE el octavo y en ANGLE el
cuarto del segundo bloque por los vetos documentados. Sin calibraciones,
controles ni segundas posiciones. Las 807 y 331 primeras fiables tienen
respectivamente 554 y 286 aceptaciones. Las 1.138 usan 768 y 864
componentes en D0 y D1. Son registros de radio anteriores.

Cada acierto se cruza con los fallos del mismo reinicio, fase, RV,
asignación (inicio y longitud), K, CFI y paridad del piloto reservado.
Un punto si es menor D o L en el acierto, o mayor T, medio por empate
y cero en contra. Promedio por estrato comparable y luego por reinicio,
con el mismo peso en cada nivel. Al exigir la misma paridad aquí se
reducen los 3.436 cruces anteriores del histórico a 1.641.

| Conjunto y modo | Reinicios comparables | Cruces | T01 | T23 | T11 | D0 | D1 | D11 | L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Histórico 2 | 18/18 | 708 | 0,58872 | 0,56507 | 0,62947 | 0,74443 | 0,85097 | 0,83411 | 0,82692 |
| Histórico 3 | 16/16 | 933 | 0,59993 | 0,56573 | 0,58417 | 0,78531 | 0,80650 | 0,77257 | 0,83893 |
| Histórico total | 34/34 | 1641 | 0,59400 | 0,56538 | 0,60815 | 0,76367 | 0,83005 | 0,80515 | 0,83257 |
| ANGLE 2 | 4/4 | 582 | 0,73634 | 0,65325 | 0,59306 | 0,86593 | 0,86402 | 0,79244 | 0,89940 |
| ANGLE 3 | 1/3 | 158 | 0,33759 | 0,64595 | 0,66449 | 0,86019 | 0,70685 | 0,72281 | 0,89975 |
| ANGLE total | 5/7 | 740 | 0,65659 | 0,65179 | 0,60735 | 0,86478 | 0,83258 | 0,77851 | 0,89947 |

El recuento directo da 1.403/1.641 y 660/740 a favor de L, sin
empates. Ninguna distancia de L está a una unidad de diezmilésima o
menos. En los 394 cruces históricos donde D0 y D1 señalan resultados
opuestos, D0 favorece al acierto 147 veces, D1 247 y L 261. En los
166 cruces análogos de ANGLE, los resultados son 86, 80 y 123.
Al comparar L con D1 por reinicio en el histórico se observan 16
mejoras, cuatro empates y 14 retrocesos. En el modo 2 hay cinco
mejoras, tres empates y diez retrocesos. Por tanto L no domina en
todos los contextos. ANGLE solo tiene un reinicio comparable de modo 3.

## Comparación prospectiva adicional

Queda fijado antes del control físico de GAIN repetir la comparación
en las primeras fiables de las series A y B admitidas, sin mezclar U
con W. Desglosar los modos y los cruces en desacuerdo. Informar la
diferencia frente a D0 y D1 y los reinicios sin comparación. Es un
diagnóstico secundario, sin umbrales de selección. No se ajustará
ningún coeficiente ni se usará L para aceptar o descartar datos.
Estos cruces comparten lecturas y no aportan ensayos independientes.

## Comparación local de la alternancia

En GAIN las parejas consecutivas j=0 y 1 usan la misma paridad de s8
y brazos opuestos. Lo mismo se cumple para 2 y 3 y así hasta 46 y
47. Se forman 24 bloques de cuatro posiciones por reinicio, sin
reutilización. Antes de medir se fija contar en cada uno si primero
acierta U, W, ambos o ninguno, y lo mismo para éxito de la pareja.
Informar en cuántas **primeras** con aceptación discordante existe
calidad comparable en las dos, exigiendo que ambas tengan asignación
fiable, mismo inicio, longitud, K, CFI, fase, RV y paridad. En esas
comparaciones, determinar si el acierto tenía menor L o mayor T11.
Indicar los empates y los bloques sin calidad comparable. No se
seleccionan subconjuntos para decidir los métodos. Los dos brazos
utilizan muestras distintas y un cambio de calidad entre posiciones
podría explicar parte de una diferencia de decisión. No aplicar
una prueba de independencia a la secuencia.
