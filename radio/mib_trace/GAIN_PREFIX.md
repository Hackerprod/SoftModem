# Ajuste temporal observable y calidad de la lectura

## Qué observó la placa

Además de la [comparación entre mitades](GAIN_HALVES.md) se comprobó
si una detección del prefijo cíclico (CP) coincide con referencias más
consistentes y más mensajes aceptados. El firmware intenta refinar el
instante nominal primero con el prefijo del símbolo 0 y, si no lo
consigue, con el del 1. Si ambos intentos fallan, conserva el instante
nominal. La bandera lock identifica si se aceptó alguna corrección.
Una corrección aceptada puede ser cero. No se deduce la bandera del
desplazamiento.

Se conservaron las mismas 807 primeras lecturas del histórico y las 331
de ANGLE, todas con asignación fiable y canal B. En el histórico hubo
181/251 aciertos con detección del CP y 373/556 con instante nominal.
En ANGLE hubo 125/150 y 161/181 respectivamente. Los intentos que no
obtuvieron asignación quedan fuera de esta comparación de símbolos.
El estado del CP procede de cada lectura ya tomada, sin repetir la
decodificación con la otra alternativa.

Para cada reinicio que contiene ambas situaciones, se resta a la
mediana de las lecturas con detección de CP la mediana de las que
usaron el instante nominal. Para los aciertos se resta la proporción.
Se presenta la mediana de las diferencias por reinicio y el número
de veces que favoreció a las lecturas con detección. T y F mejoran
al aumentar y D al disminuir.

| Indicador | Δ histórico | Favorables de 33 | Δ ANGLE | Favorables de 7 |
|---|---:|---:|---:|---:|
| Aciertos | +6,67 pp | 18 | 0 pp | 2 |
| F01 | +0,03320 | 22 | +0,04010 | 5 |
| F23 | +0,04260 | 24 | +0,06740 | 6 |
| T01 | −0,01095 | 15 | −0,01215 | 2 |
| T23 | +0,00230 | 17 | −0,01830 | 3 |
| T11 | +0,03175 | 24 | +0,05380 | 7 |
| D0 | −0,00730 | 18 | −0,00510 | 5 |
| D1 | −0,01360 | 19 | −0,00320 | 5 |
| D11 | −0,00770 | 20 | −0,01290 | 5 |

Hubo empates en un reinicio del histórico y dos de ANGLE en tasa de
acierto. Ninguno en las diferencias de las restantes medianas.
Una detección del CP puede acompañar una mejor relación señal a ruido.
Estas proporciones no miden el efecto causal de desplazar la ventana
y no justifican descartar las lecturas sin detección.

## Qué falta observar

F01 y F23 conservan el módulo del producto complejo entre referencias
vecinas del mismo puerto. Con una variación de fase constante entre
vecinas, la magnitud de ese producto sumado puede permanecer igual
aunque la interpolación entre referencias se atenúe. Por ejemplo,
la media de dos valores de igual módulo separados por un ángulo φ
tiene una amplitud relativa |cos(φ/2)|. La media de tres observaciones
con pesos 1/4, 1/2 y 1/4 y paso de fase φ tiene amplitud relativa
cos²(φ/2). Las fórmulas asumen que la variación es lineal. Un canal
real puede apartarse de esa condición.

En ANGLE se retuvo la dirección de los productos **entre símbolos**.
Falta la dirección de los productos **entre tonos**. Un desfase entre
tonos puede proceder tanto del canal como de la colocación temporal
de la ventana. No determina el retardo físico por sí mismo.

En la revisión local de srsRAN 4G
`9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a` bajo AGPL-3.0-or-later,
[chest_dl.c](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/ch_estimation/chest_dl.c#L732-L783)
pondera por potencia las estimaciones obtenidas con pilotos de cada
puerto y aplica una corrección en frecuencia. La función de
[vector_simd.c](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/utils/vector_simd.c#L1758-L1813)
devuelve el argumento negativo de la suma de productos adyacentes,
en vueltas. Es una referencia conceptual. GAIN no incorpora esa
corrección. Para contrastar esta posibilidad habría que medir la
dirección en pilotos de ajuste y comprobar en pilotos separados
si predice una parte relevante del error de interpolación, sin
confundirlo con un giro común entre símbolos.
