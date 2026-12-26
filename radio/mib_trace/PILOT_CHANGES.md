# Cuando los pilotos y los símbolos indican cosas distintas

[Resumen de las sesiones](PILOT_SESSIONS.md) · [Confirmación](CONFIRM_RESULTS.md)

Señal real anterior al primer uso físico de SOLOARENA. Análisis
exploratorio con las series SCRATCH, BALANCE, BOUNDARY, CONFIRM y
CONFIRMHOLD. Se mantienen las exclusiones técnicas de SCRATCH 6 y BALANCE
8. La serie TONE usa un combinador distinto, por eso queda fuera.
Solo primeras lecturas de confianza posteriores a la calibración.
Cada estimación A y B se calculó sobre los mismos símbolos. La
decodificación se hizo únicamente con el canal asignado. La segunda
lectura, si la hubo, se cuenta solo en la columna de pareja.

A mantiene la estimación inicial. B la renueva con pilotos de s4 y s8.
Se cuentan las zonas D0, D1 y D11 donde la dispersión de B superó la de
A. D11 pertenece a D1. No se tratan las tres medidas como independientes.
Los empates en una o más zonas se informan aparte. La coherencia T se
compara aparte en los conjuntos reservados T01, T23 y T11. Aumentar
las tres T significa que B supera estrictamente a A en las tres.
D es una medida de dispersión de magnitudes. No detecta todos los
errores de signo ni es EVM frente a símbolos conocidos.

## Primeras lecturas de confianza decodificadas con B

| Zonas con D mayor | Total | Acierto inicial | Acierto en la pareja | Suben las tres T | Acierto inicial entre estas |
|---|---:|---:|---:|---:|---:|
| 0 | 519 | 411 | 503 | 293 | 239 |
| 1 | 141 | 89 | 134 | 80 | 54 |
| 2 | 86 | 38 | 72 | 38 | 18 |
| 3 | 57 | 16 | 48 | 28 | 7 |
| Empate | 4 | 0 | 4 | 2 | 0 |

En 26 de los 34 reinicios con B se observaron ambos extremos. La tasa
de primera lectura válida fue mayor cuando las tres D bajaron en 20
reinicios, igual en dos y menor en cuatro. Ambos modos tuvieron el
mismo reparto 10/1/2. Con la segunda oportunidad los resultados por
pareja fueron 8/17/1. Tener una referencia mejor en s7, s8 y s11 a la
vez no garantiza una constelación más uniforme ni el CRC.

## Control entre turnos con A y con B

Las cuatro series intercaladas excluyen CONFIRMHOLD en esta tabla.
Los denominadores son los turnos de confianza de cada brazo y estrato.
La calidad A y B procede del mismo turno en cada comparación de D.
Las decisiones A y B pertenecen a turnos diferentes.

| Zonas con D mayor | Inicial A | Inicial B | Pareja A | Pareja B |
|---|---:|---:|---:|---:|
| 0 | 86/397 | 296/395 | 280/397 | 379/395 |
| 1 | 13/108 | 61/105 | 67/108 | 98/105 |
| 2 | 10/58 | 26/68 | 38/58 | 54/68 |
| 3 | 3/45 | 12/47 | 15/45 | 40/47 |
| Empate | 0/2 | 0/4 | 1/2 | 4/4 |

Cuando las tres D empeoran, también hay pocos aciertos con A. La
evidencia no justifica pasar a A por el solo hecho de que tenga menos
dispersión. Tampoco permite excluir recuperaciones puntuales de A.
Para demostrar complementariedad haría falta observar la decisión
de ambos estimadores sobre la misma entrada, conservar controles de
identidad y separar el efecto en primeras lecturas del efecto por pareja.

## Comprobación descriptiva independiente

Antes de soloarenacheck se fija repetir la primera tabla en los dos
bloques principales nuevos de SOLOARENA si se habilitan. Separar bloques,
modos, turnos sin asignación y empates, sin modificar la recepción
ni tomar una decisión de selección de canal con estos resultados.

## Separación entre aciertos y fallos dentro de cada reinicio

En los 34 reinicios se dieron tanto aciertos como fallos con B.
Se comparó primero la mediana de lecturas aceptadas con la de las
rechazadas en el mismo reinicio, sin usar la lectura siguiente.
La tabla da las medianas de las lecturas agrupadas y la cantidad de
reinicios con sentido favorable. La columna final es la mediana de
las 34 diferencias entre medianas, aceptadas menos rechazadas.
Escala de 0,0001 salvo el valor absoluto del giro, en milirradianes.

| Indicador | Aciertos 554 | Fallos 253 | Favorables | Empate | Diferencia |
|---|---:|---:|---:|---:|---:|
| T01 | 5057 | 4392 | 23 | 0 | +453,5 |
| T23 | 6730,5 | 5948 | 23 | 0 | +314,5 |
| T11 | 5767,5 | 4849 | 25 | 0 | +441,25 |
| D0 | 3783,5 | 4217 | 32 | 0 | −384,75 |
| D1 | 3524 | 4084 | 34 | 0 | −489,25 |
| D11 | 3495 | 4074 | 34 | 0 | −485,75 |
| Coherencia en frecuencia F01 | 3995,5 | 3376 | 20 | 0 | +245,25 |
| Coherencia en frecuencia F23 | 4873,5 | 4120 | 21 | 1 | +266,25 |
| Giro absoluto del canal inicial | 247,5 | 381 | 23 | 0 | −98 |

Una diferencia entre medianas no predice el resultado de cada lectura.
El giro se mide con el canal inicial entre s0 y s7. T01 utiliza el
canal renovado de B. No es posible recuperar el ángulo residual de B
de la magnitud de la correlación. Explorar ese ángulo requiere medidas
adicionales. Se repetirá este contraste por reinicio junto a las tablas
de SOLOARENA. Para la comparación de sesiones enteras se mantiene
la clasificación por cobertura de parejas, separada de esta tabla.

## Contrastes que no dependen de una sola mediana

Para cada uno de los 34 reinicios se cruzan todas sus primeras
lecturas válidas con todas sus primeras lecturas fallidas de confianza.
Cada cruce pertenece al mismo reinicio, fase inicial y brazo B.
Los 3.436 cruces reutilizan las mismas 807 primeras lecturas. Son
comparaciones descriptivas dependientes. El último porcentaje es
la mediana por reinicio de la fracción favorable con medio punto por
empate.

| Indicador | A favor del acierto | Igual | A favor del fallo | Mediana por reinicio |
|---|---:|---:|---:|---:|
| T01 | 2016 | 1 | 1419 | 64,30 % |
| D0 | 2713 | 0 | 723 | 79,51 % |
| T23 | 1944 | 1 | 1491 | 57,32 % |
| D1 | 2943 | 3 | 490 | 86,84 % |
| T11 | 2101 | 2 | 1333 | 61,51 % |
| D11 | 2844 | 3 | 589 | 84,69 % |

Cuando T11 y D11 apuntan en direcciones opuestas hay 1.106 cruces en
los que acertaría D11 y 362 en los que acertaría T11. D11 ordena
mejor los resultados que T11 en 28 de 34 reinicios. No se ha fijado
un umbral ni se considera el resultado una predicción fuera de muestra.

## Sesiones enteras

Al ampliar [PILOT_SESSIONS](PILOT_SESSIONS.md) con CONFIRM quedan
36 sesiones intercaladas de 22 parejas, con 16 perfectas y 20 con
algún hueco. Se incorpora TONE con su estimador de promedio A como
en el informe original. Hay 348 y 399 primeras fiables respectivamente.
La mediana de las medianas de D11 fue 0,35180 y 0,37645, la de T11
fue 0,573225 y 0,51275. Al cruzar solo reinicios de la misma serie y
fase inicial, D11 favorece a la sesión sin pérdidas en 23 de 25 cruces,
D1 en 23, D0 en 20, T11 en 19, T23 en 15 y T01 en 18.

CONFIRMHOLD se mantiene aparte por sus 48 parejas continuas. Tiene
dos reinicios perfectos y dos con alguna pérdida. D11 fue 0,34570 y
0,35260, T11 fue 0,613075 y 0,57965. Los dos cruces posibles de igual
fase favorecen a las sesiones perfectas en D1, D11 y T11. El tamaño
del grupo es reducido. En las nuevas sesiones se repetirá el contraste
de igual bloque y fase, además de los cruces dentro de un reinicio.
Un bloque sin grupos comparables se informará como tal.
