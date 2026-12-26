# Qué información representan los símbolos de cada fase

[Control GAIN](GAIN_RESULTS.md) · [Plan de comparación TWIN](TWIN_PROTOCOL.md) · [Distribución previa por mitades](TRUTH_RESULTS.md)

## Los mismos errores de amplitud pueden afectar a posiciones distintas

En las 190 asignaciones postcalibración del control GAIN se verificó
la misma geometría de recepción en Y1. CFI 1, seis bloques de recursos
a partir del primero, sin cruce de la zona central, K de 320 bits,
296 de carga útil y E de 1632 componentes. Las cuentas de esta nota
se refieren a esa geometría. Se obtienen de los índices del receptor,
no del contenido de la difusión. Para las nuevas lecturas se debe
verificar la geometría antes de aplicar la tabla.

La asignación de posiciones sigue el desentrelazado implementado
en el receptor y la organización descrita en los apartados 5.1.3.2 y
5.1.4.1 de [ETSI TS 136 212](https://www.etsi.org/deliver/etsi_ts/136200_136299/136212/14.13.00_60/ts_136212v141300p.pdf#page=14).
Los puertos se refieren al emparejamiento lógico del ecualizador de
cuatro puertos de la placa. No se miden por separado antenas físicas.

## Repeticiones dentro de una misma lectura

El búfer circular tiene 3 × (K + 4) = 972 posiciones no ficticias.
En una lectura con 1632 componentes se recorre una vuelta entera y
660 posiciones más. Desde el inicio elegido por RV, las entradas de
índice 0 a 659 se repiten exactamente 972 componentes después. Las
312 de índice 660 a 971 aparecen solo una vez en esa lectura.

Cada pareja de recursos rinde cuatro componentes. Separar las copias
por 972 supone 243 parejas, un número impar. En la geometría medida
cada bloque aporta un número par de parejas, cuatro si hay pilotos y
seis en caso contrario. El emparejamiento alterna los puertos 0 y 2
con 1 y 3 y vuelve al mismo inicio en cada bloque. Por eso las dos
apariciones del mismo índice de código cambian de grupo de puertos y
conservan el índice de componente dentro de la pareja. De las 660
repeticiones, 132 caen en el mismo bloque de recursos y las otras
528 en otro. La independencia de sus errores no se deduce del cambio.

| Zona de estimación de canal | Símbolos | Índices | Primera de dos | Única | Segunda de dos |
|---|---|---|---:|---:|---:|
| Antes de renovar | 1 a 3 | 0–383 | 384 | 0 | 0 |
| Renovación de 0 y 1 | 4 a 7 | 384–863 | 276 | 204 | 0 |
| Tras renovar también 2 y 3 | 8 a 13 | 864–1631 | 0 | 108 | 660 |
| Dentro de la fila anterior, cola de D11 | 11 a 13 | 1248–1631 | 0 | 0 | 384 |

La primera mitad usada para D0 termina en 767. Incluye 108
componentes únicas. D1 tiene las 204 únicas restantes y las 660
segundas apariciones. Las 384 componentes de D11 son segundas
apariciones de los índices 276 a 659. De sus primeras copias, 108
preceden a la primera renovación y 276 llegan durante la segunda
zona de estimación. Cuando se modifica la confianza de una posición
repetida, puede cambiar qué signo prevalece al combinar las dos
observaciones. En una posición única solo puede cambiar la magnitud
o quedar en cero bajo el peso no negativo y la cuantización actual.

## ¿Dónde están las apariciones de los 296 bits sistemáticos de carga?

Esta tabla cuenta solo la parte sistemática de la carga, sin CRC,
terminación ni paridades de codificación. Las tres columnas centrales
cuentan apariciones. Las dos últimas clasifican los 296 bits distintos.

| Fase | RV | Antes de s4 | s4–7 | s8–13 | De ellos en s11–13 | Solo una vez | Dos veces |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 277 | 0 | 296 | 25 | 19 | 277 |
| 2 | 2 | 0 | 296 | 178 | 178 | 118 | 178 |
| 4 | 3 | 147 | 149 | 296 | 248 | 0 | 296 |
| 6 | 1 | 55 | 142 | 154 | 0 | 241 | 55 |

En la fase 6, D11 y R no observan ninguna de las 296 posiciones
sistemáticas de carga. Las observaciones restantes de esa cola
pueden contribuir a la decodificación a través del resto del código.
La fase 4 tiene las dos observaciones de cada uno de esos 296 bits.
La clasificación no mide errores, no separa el efecto de la fase del
efecto de RV y no establece que una fase deba preferirse.

## Reproducción de los índices

Se compararon dos recorridos sobre las 6528 posiciones de las cuatro
RV sin diferencias. En uno, generar la posición circular a partir de
cada entrada del código y ordenar por distancia desde el inicio de RV.
En el otro, recorrer directamente el búfer según rm_isdummy y la tabla
RMPERM de dl_rar.c de GAIN, reconstruyendo la posición de cada flujo.

Para el primero, M = ceil((K+4)/32), P = 32M y p = P − (K+4).
Para i entre 0 y K+3 escribir b = i+p. Sea f(b) el valor
M × inversión de cinco bits de (b módulo 32) + floor(b / 32).
Los tres índices son f(b), P + 2f(b) y P + 1 + 2f((b−1) módulo P).
Ordenar por la distancia módulo 3P desde M × (24RV + 2). Repetir
hasta E y contar como sistemáticas de carga las entradas del primer
flujo con i entre 0 y 295. Cada símbolo 1, 4, 7, 8 y 11 usa 96
componentes en la geometría citada, los otros ocho usan 144 cada uno.
Se reproducen además las cantidades de la tabla por mitades de TRUTH.

Antes de recoger TWIN se deja fijado informar las cuatro clases de
decisión de cada fase y los ceros creados y recuperados en cada una.
La cuenta de ceros en GAIN y TWIN es anterior a la suma de repeticiones.
Sin conservar información de su posición individual no se repartirán
esos ceros entre índices únicos y repetidos ni se deducirá la tasa
real de cambios de signo después de esa suma.

## Comparación física por fase en el histórico continuo

Se revisaron los cuatro reinicios de CONFIRMHOLD y los siete
principales admitidos de ANGLE. Se excluyeron el control de ANGLE y
el reinicio B4 vetado. En las 1.056 posiciones tras calibrar hubo
20 sin asignación y 1.036 asignaciones fiables. Las 1.036 compartían
la geometría anterior. Para aislar lecturas sin suma, en las fases
0 y 2 se usaron todas las primeras fiables. En 4 y 6 se muestran aquí
solo las fiables cuya primera posición también se había aceptado.
Así se evita incluir una suma o una primera ausente en esas dos filas,
aunque queda una selección favorable a los períodos de buena señal.

Se cruzaron aciertos y fallos de cada reinicio y fase a igual RV,
geometría y paridad del piloto. Un punto si el indicador favoreció
al acierto y medio en empate. Primero se promediaron los cruces por
estrato, luego los estratos por reinicio y por último los reinicios
comparables por igual. Valores más altos representan mejor ordenación
de aciertos y fallos, no mayor magnitud del indicador.

| Fase | Válidas / fiables usadas | Reinicios comparables | Cruces | T01 | T23 | T11 | D0 | D1 | D11 | L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 239/281 | 6/6 | 690 | 0,75287 | 0,64920 | 0,69501 | 0,87468 | 0,89054 | 0,83162 | 0,90821 |
| 2 | 206/238 | 3/5 | 561 | 0,48561 | 0,55448 | 0,62337 | 0,85093 | 0,83194 | 0,81295 | 0,91461 |
| 4 | 206/233 | 6/6 | 412 | 0,68774 | 0,54046 | 0,60183 | 0,93326 | 0,90267 | 0,88334 | 0,94056 |
| 6 | 194/205 | 5/5 | 182 | 0,65664 | 0,71296 | 0,64038 | 0,87793 | 0,80821 | 0,67943 | 0,88452 |

Las otras 79 asignaciones correspondieron a 70 segundas con suma
(34/39 aceptadas en fase 4 y 30/31 en 6) y nueve segundas tras
primera sin asignación (5/7 y 2/2). No se han incorporado al contraste
anterior. Las cifras proceden de las mismas fuentes que los anteriores
análisis, con las cuatro fases desglosadas.

En estos conjuntos, [L](GAIN_HALVES.md) ordenó mejor que D11 en las
cuatro fases. La diferencia es mayor en la fase 6 donde la cola no
contiene posiciones sistemáticas de carga. En esa fase solo se
observaron once fallos en el grupo comparado. Hay dependencia entre
cruces y la composición de los símbolos no es la única diferencia.
La serie principal TWIN debe observar ambas fases de cada reinicio
sin depender de la decisión de la primera. La comparación por fase
se mantiene separada de la decisión sobre los pesos.

## Cuando los pilotos y la dispersión discrepan

En cada cruce de las 957 posiciones empleadas en la tabla anterior
se comprobó si T11 era mayor en el acierto y si L era menor en ese
mismo acierto. Los cruces en los que coinciden se dividen entre
ambos correctos y los dos equivocados. En los que discrepan se
indica cuál ordenó mejor las dos observaciones. Separar cualquier
empate en T11 o L. No hay desempate por un tercer indicador.

| Fase | Ambos correctos | Solo L | Solo T11 | Ambos equivocados | Empate |
|---|---:|---:|---:|---:|---:|
| 0 | 373 | 243 | 52 | 22 | 0 |
| 2 | 331 | 187 | 33 | 10 | 0 |
| 4 | 234 | 149 | 20 | 9 | 0 |
| 6 | 113 | 46 | 15 | 8 | 0 |
| Total | 1051 | 625 | 120 | 49 | 0 |

Sobre 1.845 cruces, hubo 745 desacuerdos, 625 de ellos a favor
de L. Dando igual peso a los estratos comparables de un reinicio y
luego igual peso a los once reinicios con comparaciones, la fracción
favorable a L entre desacuerdos fue 0,85586. Se calculó dividiendo la
media de la proporción «solo L» por la suma de esa media y la de
«solo T11». En 11 de 11 reinicios la primera superó a la segunda.
Los 1.845 cruces reutilizan observaciones. Ninguna de estas cifras es
una tasa de detección ni demuestra que cambiar el receptor en función
de la dispersión mejore una lectura.

Antes de los controles TWIN se fija repetir la tabla en los nuevos datos,
agrupando por reinicio, fase, RV, geometría, K, CFI, paridad y orden.
Comparar cada método por separado sobre las mismas asignaciones,
excluidas las identidades, sin seleccionar según el otro método.
El control se mantiene separado. La tabla describe si esta diferencia
se mantiene al comparar éxitos y fallos de cada ruta por sí sola.
No altera el contraste ni la regla de aceptación de TWIN.


## Lecturas vecinas por calidad, sin reutilización dentro de una tabla

El análisis anterior compara todos los aciertos y fallos compatibles.
Para evaluar cuánto ordena cada indicador cuando el otro cambia menos,
se repitió el cálculo con parejas disjuntas. Para cada estrato ordenar
todas las lecturas elegibles antes de consultar su aceptación, de mejor
a peor valor del indicador de emparejamiento, con empate por índice PH
creciente. Tomar las dos primeras, las dos siguientes y así hasta el
final. Dejar aparte la última si la cantidad es impar. Repetir por
separado invirtiendo por completo el orden para ver la influencia de
ese extremo. Ninguna distancia se usa para eliminar parejas.

En estas 957 lecturas históricas se apartan 19 extremos de estratos
impares, no necesariamente los mismos al invertir. En cada pareja
con un acierto y un fallo se da un punto si el otro indicador favorece
al acierto y medio si empata. Se informa la fracción bruta y la media
de puntuaciones con igual peso por estrato y luego reinicio comparable.
Se mide la distancia en el indicador de emparejamiento para los
desacuerdos de aceptación. Escala de los indicadores de 0 a 1.

| Emparejado por | Comienzo | Ambos pasan | Ninguno pasa | Aciertos del otro indicador | Media por reinicio | Reinicios > 0,5 / = 0,5 | Distancia mediana / máxima |
|---|---|---:|---:|---:|---:|---:|---:|
| T11 | Mejor | 371 | 9 | L 83/89 | 0,96591 | 11 / 0 | 0,01500 / 0,16630 |
| T11 | Peor | 369 | 12 | L 81/88 | 0,92803 | 11 / 0 | 0,01340 / 0,16630 |
| L | Mejor | 390 | 23 | T11 36/56 | 0,57639 | 7 / 1 | 0,00656 / 0,13813 |
| L | Peor | 383 | 26 | T11 39/60 | 0,53030 | 6 / 1 | 0,00643 / 0,13813 |

No hubo empates individuales en las parejas con resultados distintos.
Hay once reinicios comparables en las cuatro filas. Al formar parejas
por T11, los símbolos menos dispersos distinguieron los aciertos aun
en reinicios en los que los pilotos por sí solos aportaban poco.
Condicionando en sentido contrario el piloto ordenó con menos
regularidad. Esta aproximación no fija la otra variable exactamente.
En particular las distancias máximas impiden presentar las parejas
como equivalentes. Invertir el orden no constituye una muestra nueva.

Antes de los controles TWIN se fija repetir ambas ordenaciones de esta
tabla en la serie principal de acuerdo con las estratificaciones del
apartado anterior. No se suman las dos ordenaciones ni las dos rutas.
Las parejas disjuntas se refieren al recuento de mediciones, sin
asumir independencia temporal ni que el indicador sea causa del fallo.


## Contraste histórico en otros 30 reinicios

Para verificar la dependencia del resultado anterior de las sesiones
continuas, se aislaron los primeros 30 reinicios comparables de
[la serie de dos mitades](GAIN_HALVES.md). Se dejaron aparte los
cuatro de CONFIRMHOLD que ya habían participado en el análisis. No se
emplean sesiones de ANGLE en esta tabla. SCRATCH 6 y BALANCE 8
siguen vetadas. BALANCE usa la misma imagen que SCRATCH.
Se comprobaron las huellas de las cuatro series, los dos ejemplares
de cada paquete Y1 con su CRC y las medidas de SMT y SPAN.

En estas series son primeras lecturas de las fases 0 y 2 con el canal
temporal B en turnos intercalados. Tras la calibración hay 22 primeras
por reinicio. De las 660 programadas, 41 no tenían asignación fiable
y 619 sí. Se repitieron los cruces de todos los aciertos y fallos
compatibles y se contabilizó el desacuerdo de L frente a T11.

| Serie | Aceptadas / fiables | Ambos correctos | Solo L | Solo T11 | Ambos equivocados | Empate | Predominó L |
|---|---:|---:|---:|---:|---:|---:|---:|
| SCRATCH | 102/152 | 139 | 112 | 34 | 19 | 0 | 7/7 |
| BALANCE | 79/141 | 124 | 83 | 30 | 28 | 1 | 5/7 |
| BOUNDARY | 97/163 | 124 | 115 | 32 | 21 | 0 | 7/8 |
| CONFIRM | 117/163 | 154 | 76 | 27 | 10 | 1 | 7/8 |
| Total | 395/619 | 541 | 386 | 123 | 78 | 2 | 26/30 |

En el emparejamiento sin reutilización quedaron aparte 45 extremos.
En las filas siguientes las tres cantidades centrales son favorables,
empates y contrarios respecto del segundo indicador, solo para parejas
con aceptación diferente. En cada orden se formaron 287 parejas.

| Emparejado por | Comienzo | Ambos pasan | Ninguno pasa | Resultado del otro indicador | Media | Reinicios > 0,5 / = 0,5 / total |
|---|---|---:|---:|---|---:|---:|
| T11 | Mejor | 124 | 45 | L 97 / 0 / 21 | 0,79741 | 23 / 4 / 29 |
| T11 | Peor | 127 | 52 | L 91 / 0 / 17 | 0,82471 | 23 / 4 / 29 |
| L | Mejor | 149 | 56 | T11 48 / 1 / 33 | 0,54762 | 12 / 7 / 28 |
| L | Peor | 133 | 68 | T11 50 / 0 / 36 | 0,55056 | 13 / 9 / 30 |

Aquí se observa el mismo orden general, con excepciones. Incluso a
igual fase, RV, asignación y paridad, los valores de los vecinos no
coinciden exactamente. La distancia mediana en T11 para aceptación
discordante fue 0,0258 y 0,0208 en cada orden, con máximas de 0,1968
y 0,2332. En L fue 0,00774 y 0,00906, con máximas de 0,08138 y 0,06328.
Las diferencias entre las dos muestras históricas no son una
comparación aleatorizada de la calidad en el tiempo.
