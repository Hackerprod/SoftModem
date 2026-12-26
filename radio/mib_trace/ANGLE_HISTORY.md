# Ángulo de la referencia inicial y separación de resultados

[Pilotos y símbolos tras la ecualización](PILOT_CHANGES.md)

Antes de abrir ANGLE, la observación disponible con signo es la del
canal original A en s7 respecto de s0, aunque se haya aplicado el
canal B. En los datos históricos se guarda el ángulo en milirradianes
y la magnitud de la correlación en diezmilésimas. Se estimó la parte
real de A multiplicando la magnitud T01A por el coseno del ángulo
archivado. Este cálculo pierde la precisión que ya se perdió al
registrar los dos valores. Es una aproximación histórica.

Se reutilizaron exactamente los 34 reinicios de PILOT_CHANGES con 807
primeras fiables bajo B. Cada primera aceptada se cruzó con cada
primera fallida de su mismo reinicio, dejando medio punto por empate
y dando el mismo peso a los reinicios para el recuento de victorias.
Los cruces se solapan. Mejorar o empeorar un orden no implica corregir
la señal ni recuperar un mensaje.

| Fase | Reinicios | Cruces | Puntos por T01A | Puntos por su proyección | Reinicios donde mejora / empata / empeora |
|---|---:|---:|---:|---:|---:|
| 0 | 18 | 1492 | 902,5 | 912 | 9 / 2 / 7 |
| 2 | 16 | 1944 | 1067 | 1051 | 6 / 2 / 8 |
| Ambas | 34 | 3436 | 1969,5 | 1963 | 15 / 4 / 15 |

La proyección colocó la lectura correcta por delante en 137 cruces en
los que T01A favorecía el fallo. Sucedió lo contrario en 144. El
efecto agregado depende del modo y no hay una ventaja uniforme.
La fase inicial de captura se corresponde también con un RV específico.

La comparación de interés se refiere a T11B, calculado con los pilotos
reservados frente al canal temporal que se aplicó realmente. Ese ángulo
queda indeterminado en los datos históricos. Tampoco se puede deducir
el giro de s11 a partir del ángulo anterior de s7. Por eso ANGLE
requiere un registro independiente y debe distinguir el resultado
de la medición, la decisión del decodificador y el ritmo de recepción.

## Comprobación con los estratos del protocolo ANGLE

Se reprodujo también el cálculo prospectivo con las magnitudes
anteriores, la dispersión invertida y la aproximación histórica de
01A. Primero se comparan acierto y fallo dentro del reinicio, misma
fase, RV, ubicación y tamaño de la asignación, K, CFI y paridad de
s8. Se promedia por estrato y luego por reinicio con igual peso.
Aquí el puntaje de cada cruce es 1/0,5/0 según el indicador ordene
mejor la lectura aceptada, empate o favorezca la fallida.

| Serie | Primeras fiables | En estratos mixtos | Estratos mixtos | Cruces |
|---|---:|---:|---:|---:|
| SCRATCH | 152 | 141 | 13 | 304 |
| BALANCE | 141 | 119 | 12 | 266 |
| BOUNDARY | 163 | 152 | 15 | 292 |
| CONFIRM | 163 | 134 | 13 | 268 |
| CONFIRMHOLD | 188 | 166 | 7 | 511 |
| Todas | 807 | 712 | 60 | 1641 |

Los 34 reinicios tienen al menos un estrato mixto. Las 95 lecturas
fiables restantes pertenecen a estratos con un solo resultado.
En particular los cuatro reinicios de CONFIRMHOLD aportan 86, 245,
22 y 158 cruces. Los cruces reutilizan observaciones.

| Fase | T11B | −D11B | T23B | −D1B | T01B | −D0B | T01A | Proyección aprox. 01A |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0,62947 | 0,83411 | 0,56507 | 0,85097 | 0,58872 | 0,74443 | 0,59683 | 0,60021 |
| 2 | 0,58417 | 0,77257 | 0,56573 | 0,80650 | 0,59993 | 0,78531 | 0,55297 | 0,53771 |
| Ambas | 0,60815 | 0,80515 | 0,56538 | 0,83005 | 0,59400 | 0,76367 | 0,57619 | 0,57080 |

D11 ordenó mejor que T11 en 28 de 34 reinicios, sin empate.
La proyección aproximada 01A mejoró el orden de T01A en 12
reinicios, empató en cinco y empeoró en 17. La diferencia frente al
análisis inicial procede del emparejamiento adicional y la ponderación
por estrato. No hay medidas P11B históricas.

## Desacuerdos de signo dentro de un mismo tipo de lectura

Análisis exploratorio en BOUNDARY y CONFIRM, las dos series en que
se midió la primera palabra sistemática frente al resultado aceptado.
Se conserva B. Separar primeras aceptadas directamente de primeras
fallidas recuperadas al combinar. Dentro de la misma sesión, tipo de
lectura, paridad, fase, RV y geometría de asignación, se cruzaron las
lecturas con tasas distintas de desacierto. Se comparó la proporción
de signos en desacuerdo entre los K−24 sistemáticos no nulos. Se
eliminaron de ese denominador los ceros y se mantuvieron las lecturas
sin referencia fuera de este análisis.

| Serie y tipo | Con referencia | En grupos comparables | Sesiones comparables | Cruces con tasa distinta | Tasas iguales | T11 | −D11 |
|---|---:|---:|---:|---:|---:|---:|---:|
| BOUNDARY directa | 97 | 96 | 8 | 314 | 1 | 0,6159 | 0,5752 |
| CONFIRM directa | 117 | 117 | 8 | 410 | 2 | 0,6316 | 0,6256 |
| BOUNDARY rescatada | 48 | 45 | 7 | 74 | 0 | 0,7071 | 0,4286 |
| CONFIRM rescatada | 34 | 31 | 8 | 44 | 1 | 0,6521 | 0,4958 |

Un punto favorece a la lectura con menos desacuerdos, medio punto
a un empate del indicador. Promedios por estrato y sesión. En las
15 sesiones comparables de rescatadas T11 ordenó mejor que D11 en
nueve, igual en tres y peor en tres. Son pocas observaciones,
reutilizadas entre cruces. El control de signos depende de la propia
palabra aceptada por el receptor. Estos resultados no ofrecen una
tasa independiente de errores de bit. D11 puede separar aciertos de
fallos sin ser la mejor medida de los desacuerdos entre dos primeras
lecturas que fallaron y luego se recuperaron.

## Lectura geométrica de los dos indicadores

Para interpretar los resultados de ANGLE se añade esta identidad antes
de obtener los nuevos datos. Si u y v son la predicción y la referencia
del piloto, normalizadas por separado para tener norma uno, entonces
Z es su producto interno complejo. Con T y P expresadas como fracciones
de uno, la distancia cuadrática es

~~~text
||u − v||² = 2 (1 − P) = 2 (1 − T) + 2 (T − P)
~~~

El primer sumando es la distancia mínima que quedaría al permitir un
único giro común del vector predicho. El segundo expresa la parte que
ese giro ideal podría eliminar en esas referencias. Se obtiene
maximizando la parte real de Z entre todos los giros posibles, que da
su módulo. Si la correlación es nula, el segundo término es cero aun
cuando la dirección queda indeterminada.

La identidad describe vectores de pilotos normalizados y pierde la
escala absoluta. No estima la distorsión de los símbolos de datos,
la potencia del ruido ni el origen de la diferencia. Una rotación
que se calcule usando el mismo piloto que se pretende predecir solo
da un límite retrospectivo. Como descripción, sumar por separado los
dos términos de s11 con B en primeras asignaciones aceptadas y
fallidas e indicar la fracción del segundo sobre la distancia total
si el denominador es positivo. Conservar los enteros registrados y
señalar cualquier inconsistencia de redondeo. Este desglose no altera
el dictamen ni el estimador de recepción.
