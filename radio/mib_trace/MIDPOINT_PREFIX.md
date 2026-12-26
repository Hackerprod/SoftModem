# MIDPOINT · Prefijo, pilotos y dispersión

[Valor histórico del prefijo](GAIN_PREFIX.md) · [Geometría de la nueva ventana](MIDPOINT_PROTOCOL.md)

## Qué se puede observar cuando vuelve la referencia

Se compararon las correcciones registradas del prefijo en los once
reinicios continuos de [TWIN_PHASE](TWIN_PHASE.md) y en los otros 30
intercalados del mismo documento. Se conservan sus exclusiones. En
esta parte se usan todas las posiciones posteriores a la calibración,
incluso sin asignación, sin considerar la decisión del decodificador.
Para cada detección después de la primera se mide la diferencia
absoluta entre la corrección observada y tres referencias que ya se
conocían en el instante anterior. La primera es cero, la segunda la
última corrección observada y la tercera la mediana de todas las
correcciones detectadas hasta ese punto en el mismo tramo, sin incluir
la medición que se predice. No interviene el estado de otro reinicio.

El error absoluto se promedia por reinicio y luego entre reinicios.
La unidad es una posición a 15,36 MHz. Se desglosan las detecciones
tras al menos una lectura sin referencia. Pueden separar tiempos
distintos y la corrección a la que se compara cada predicción ya
está sujeta a incertidumbre. No se mide el error absoluto del reloj.

| Serie | Detecciones comparadas | Promedio con cero | Última | Mediana previa | Reinicios donde última / mediana mejoran sobre cero |
|---|---:|---:|---:|---:|---:|
| Continuas | 496 | 9,996 | 4,547 | 4,469 | 9 y 11 de 11 |
| Continuas tras hueco | 221 | 10,004 | 4,677 | 4,545 | 9 y 11 de 11 |
| Intercaladas | 837 | 7,232 | 4,861 | 4,324 | 14 y 23 de 30 |
| Intercaladas tras hueco | 458 | 7,239 | 4,667 | 4,387 | 19 y 24 de 30 |

## Qué se sabe durante el hueco

Predecir la próxima detección no dice qué efecto tendría corregir
las lecturas sin referencia. En las once sesiones continuas, de 519
primeras lecturas fiables, 223 tenían detección propia, 12 sin ella
no tenían una anterior tras calibrar, y 284 permitían evaluar esta
última pregunta de forma descriptiva con el receptor sin cambiar.

Se cruzaron lecturas sin detección propia de la misma sesión, fase,
RV, geometría y paridad. Se eligió como predictor el valor absoluto
de la mediana de correcciones detectadas anteriores en el mismo
tramo. En las 1.362 comparaciones con predictor distinto se da un
punto si la lectura con el predictor mayor tuvo más dispersión, menor
coherencia de piloto o peor aceptación, evaluando cada indicador por
separado. Medio punto en empates. Se promedia primero por estrato y
luego por sesión. Los cruces reutilizan mediciones.

| Indicador | Puntuación | Reinicios con puntuación superior a 0,5 de 11 |
|---|---:|---:|
| L mayor | 0,50272 | 4 |
| D1 mayor | 0,47661 | 4 |
| D11 mayor | 0,45505 | 3 |
| T11 menor | 0,52491 | 6 |
| T01 menor | 0,45754 | 4 |
| T23 menor | 0,44275 | 4 |
| Menos aciertos | 0,50223 | 4 |

En aceptación hubo 1.028 empates, 217 cruces favorables y 117
contrarios antes de equilibrar los estratos y las sesiones. El
resultado depende del peso dado a los grupos. No justifica cambiar el
retorno nominal ni declarar que el ajuste temporal sea irrelevante.
Se conserva el receptor sin alteración de este ajuste.

## Comprobación descriptiva prevista

En los bloques principales de MIDPOINT, si se admiten, informar la
primera tabla usando todas las posiciones del tramo de diagnóstico y
repetir la segunda con las asignaciones de doble decisión posteriores
a calibrar, sin identidades, separando U y W y añadiendo el orden del
decodificador al estrato. Una identidad previa puede proporcionar una
detección del prefijo. No se usa como resultado de dos métodos. Los
120 ms de la nueva serie cambian tanto la edad de la referencia como
la probabilidad de observar una variación temporal entre detecciones.
No juntar el histórico con el nuevo conjunto ni imputar las medidas
ausentes. No forma parte de la decisión sobre W.
