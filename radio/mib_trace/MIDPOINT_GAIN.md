# MIDPOINT · Dónde importa el peso de la señal

[Protocolo de la medición](MIDPOINT_PROTOCOL.md) · [Resultado de los controles previos](TWIN_RESULTS.md)

## Hipótesis descriptiva

Dos lecturas con magnitudes igual de dispersas pueden tener el error
distribuido de forma distinta entre componentes de mayor y menor
potencia estimada. ¿En qué medida el aumento de aciertos con W se
concentra en las que tienen valores bajos de C y R? El segundo
control de TWIN aportó el indicio inicial. Se comprobará por separado
en todos los reinicios principales de MIDPOINT antes de proponer
un cambio del receptor. Esta comprobación descriptiva no determina
la admisión ni modifica la regla de dirección.

Para cada observación se dispone de dos decisiones sobre los mismos
símbolos. Definir B = aceptación W − aceptación U. Vale +1 en 01,
0 en 11 y 00 y −1 en 10. La diferencia de B entre dos observaciones
ordena el beneficio de W. No implica que el conjunto de las señales
de ambos instantes sea idéntico.

Los indicadores se definen en [GAIN](GAIN_PROTOCOL.md). Valores
pequeños de C indican ganancia concentrada en pocos pares. Valores
de R inferiores a uno indican mayor concentración de las desviaciones
cuadráticas de magnitud en las componentes de menor potencia estimada.
Ambos se calculan en el tramo final s11 a s13. La dispersión L se
calcula en las dos mitades de la asignación. Los indicadores comparten
el mismo estimador y no se tratan como independientes. La desviación
de magnitud respecto a su media no es el error respecto al símbolo
enviado. No se dispone de una referencia exacta para todos los fallos.

## Cálculo fijado antes de medir

Excluir las identidades y conservar únicamente las decisiones dobles
verificables. Separar los vetos completos y dar cuenta de las posiciones
sin asignación. Dentro de cada reinicio, fase, RV, geometría de
recursos, K, CFI, paridad y orden de ejecución, cruzar dos a dos las
lecturas con B distinto. Un punto si la de mayor beneficio tuvo C
menor, R menor, L mayor o T11 menor, calculado por separado para cada
indicador. Medio punto por empate. No evaluar R en un cruce indefinido
ni estimar ceros a partir de valores faltantes. Informar los cruces
por clase y las medias primero por estrato y después por reinicio,
con el mismo peso en cada nivel. Distinguir 01 frente a 11 de 01
frente a 00. El primero contrasta con aciertos comunes, el segundo
con fallos comunes. Si hay 10, mantener también esos cruces.

Como comprobación, emparejar sin repetición dentro del mismo estrato,
en el orden de [TWIN_PHASE](TWIN_PHASE.md). Formar parejas contiguas
por L (mayor primero) y por separado por T11 (menor primero). Desempatar
mediante el índice PH creciente sin usar el resultado. Apartar el último
elemento de cada estrato con tamaño impar. Repetir invirtiendo por
completo cada orden. En cada una de las cuatro tablas, informar el
número de parejas con igual B, el de parejas con distinto B, distancias
mediana y máxima entre las de distinto B y las puntuaciones para C y R
en esas mismas parejas. Las repeticiones al invertir no forman datos
nuevos. No eliminar distancias grandes. Esta comprobación solo aproxima
el emparejamiento por calidad y no elimina toda diferencia de señal.

## Origen de la hipótesis

El control 2 de TWIN, único íntegro, tenía 79 asignaciones comparables.
Hubo 154 cruces con distinto B, de ellos 142 entre 01 y 11, y 12
entre 01 y 00. Con igual peso por estrato se obtuvieron 0,84853 para
C menor, 0,85458 para R menor, 0,83878 para L mayor y 0,48031 para
T11 menor. No hubo 10. No se usa el primer control vetado.

| Emparejamiento | Parejas | B igual | B distinto | C menor | R menor | Distancia mediana / máxima |
|---|---:|---:|---:|---:|---:|---:|
| L mayor al principio | 39 | 28 | 11 | 8 | 10 | 0,01819 / 0,05479 |
| L menor al principio | 39 | 25 | 14 | 10 | 12 | 0,01920 / 0,05479 |
| T11 menor al principio | 39 | 18 | 21 | 19 | 18 | 0,02220 / 0,37090 |
| T11 mayor al principio | 39 | 19 | 20 | 19 | 18 | 0,02185 / 0,37090 |

Quedó una observación sin pareja en cada orden. No hubo empates
individuales de C o R entre las parejas con B distinto. En la primera
fila diez parejas comparaban 01 con 11 y una comparaba 01 con 00.
Esto no basta para predecir qué fallo individual responderá a la
ponderación. El número de controles útiles y la distancia máxima de
los emparejamientos por piloto limitan la interpretación.
