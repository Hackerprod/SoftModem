# PRISM · Análisis exploratorio de los tramos de menor calidad

Esta comprobación es secundaria y se mantiene separada del
[protocolo de decisión](PRISM_PROTOCOL.md). No introduce umbrales para
descartar lecturas ni modifica la elección de la ruta.

## Formación de la pregunta con PACED

En la serie [PACED](PACED_PILOTS.md) se recibieron las 80 lecturas
programadas aplicando la ponderación W en dos de los siete reinicios
admitidos. A4 tuvo 16/16 controles de identidad y B3 15/16. Las
identidades repiten la ruta programada, que puede ser U o W. Por ello,
solo A4 completó las 96 posiciones de ese programa combinado. No se
cuenta A2, que conserva su exclusión por el sondeo independiente.

Mediana de las medianas de sesión, con el mismo peso por reinicio.
Se usan las lecturas con asignación, incluidas las que fallan al final.

| Grupo | Reinicios | Con medida / plan | T01 | T23 | T11 | D0 | D1 | D11 | L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 80 de 80 | 2 | 160/160 | 0,56370 | 0,69295 | 0,616775 | 0,36415 | 0,343925 | 0,34135 | 0,353972 |
| Con pérdidas | 5 | 381/400 | 0,52560 | 0,59775 | 0,580300 | 0,39010 | 0,364800 | 0,36540 | 0,376382 |

Para los cinco cruces posibles dentro de un mismo modo se tomó la
mediana por estrato de fase, paridad y orden, con la misma geometría y
RV, y se promediaron las diferencias sobre estratos comunes.
Siempre se resta a la sesión de 80/80 la sesión con pérdidas.

| Cruce | Δ T11 | Δ L | Δ T11 con cuarto temporal | Δ L con cuarto temporal |
|---|---:|---:|---:|---:|
| B3 y A1 | +0,05696 | −0,02474 | +0,06504 | −0,02484 |
| B3 y A3 | +0,07528 | −0,05390 | +0,09316 | −0,05999 |
| A4 y B2 | −0,00443 | −0,01352 | +0,02210 | −0,02119 |
| A4 y B4 | +0,06681 | −0,02962 | +0,05844 | −0,04086 |
| B3 y B1 | +0,01953 | −0,02309 | +0,04505 | −0,03287 |

El único contraste en sentido opuesto para T11 desaparece al separar
los cuatro cuartos temporales. Cada comparación cubre los ocho
estratos sin cuarto y los 32 con cuarto. El mismo reinicio se
reutiliza varias veces. El contraste no identifica una causa.

## Observaciones de las colas en PACED

| Sesión | W / 80 | Con medida | Percentil 10 de T11 | Percentil 90 de L |
|---|---:|---:|---:|---:|
| A1 | 74 | 78 | 0,40380 | 0,43381 |
| A3 | 37 | 72 | 0,28920 | 0,49821 |
| A4 | 80 | 80 | 0,50870 | 0,40599 |
| B1 | 53 | 74 | 0,36730 | 0,48990 |
| B2 | 63 | 80 | 0,34230 | 0,45087 |
| B3 | 80 | 80 | 0,47170 | 0,42043 |
| B4 | 65 | 77 | 0,41090 | 0,46748 |

## Contraste descriptivo en otras series

Para cada serie y cada ruta se conservan las 80 posiciones al contar
aciertos y se excluyen las 16 identidades. En las posiciones con
asignación calcular por reinicio la mediana, el percentil 10 de T11 y
el 90 de L. Usar rango más próximo superior, es decir la posición
techo(p × n) en la lista ascendente con origen uno. Las pérdidas de
asignación carecen de T11 y L. No mezclar series o rutas ni condicionar
la disponibilidad de una ruta a la de la otra.

En cada par de reinicios admitidos del mismo modo, registrar si el de
más aciertos presenta T11 mayor y L menor, con las dos medianas y
con los dos percentiles. Contar cada indicador, la conjunción,
los empates y las inversiones. Diferenciar el total de aciertos de
los agotamientos con asignación, para los que sí hay medidas. Como
sensibilidad, ordenar por proporción de aciertos entre asignadas.
Se preservan los empates de desenlace aparte. No se extrapola una
probabilidad de éxito ni se selecciona una ruta con estos datos.
TIDE y BUOY son archivos anteriores ya vistos. PRISM se registra
después de definir este análisis, sin cambiar el ensayo físico.

## Comprobación retrospectiva en TIDE y BUOY

Todas ordena por aceptaciones sobre 80 posiciones programadas.
Asignadas usa aceptaciones sobre las posiciones con asignación propia.
Los empates de resultado se retiran de las columnas de concordancia.
T, L y ambas indican la fracción de los pares en que el indicador
favorece al reinicio con más aciertos. Gana y pierde cuentan cambios
de la conjunción al usar los percentiles en lugar de las medianas.

| Serie | Ruta | Base | Sesiones | Pares | Empates | T med. | L med. | Ambas med. | T p10 | L p90 | Ambas p | Gana | Pierde |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| TIDE | A | Todas | 7 | 9 | 4 | 2/5 | 4/5 | 2/5 | 2/5 | 3/5 | 2/5 | 0 | 0 |
| TIDE | A | Asignadas | 7 | 9 | 3 | 5/6 | 5/6 | 4/6 | 3/6 | 4/6 | 3/6 | 0 | 1 |
| TIDE | B | Todas | 7 | 9 | 3 | 3/6 | 4/6 | 1/6 | 3/6 | 2/6 | 1/6 | 1 | 1 |
| TIDE | B | Asignadas | 7 | 9 | 7 | 2/2 | 0/2 | 0/2 | 1/2 | 0/2 | 0/2 | 0 | 0 |
| BUOY | A | Todas | 5 | 4 | 0 | 4/4 | 3/4 | 3/4 | 4/4 | 3/4 | 3/4 | 1 | 1 |
| BUOY | A | Asignadas | 5 | 4 | 0 | 4/4 | 3/4 | 3/4 | 4/4 | 3/4 | 3/4 | 1 | 1 |
| BUOY | B | Todas | 5 | 4 | 1 | 1/3 | 1/3 | 1/3 | 1/3 | 0/3 | 0/3 | 0 | 1 |
| BUOY | B | Asignadas | 5 | 4 | 1 | 1/3 | 1/3 | 1/3 | 1/3 | 0/3 | 0/3 | 0 | 1 |

Sobre el total programado, los percentiles no mejoran el recuento
conjunto en ningún grupo. En BUOY B baja de uno de tres a cero de tres.
Con la tasa condicionada a asignación se mantiene el patrón y en TIDE A
también cae la concordancia. En los indicadores no hubo empates exactos.
La comparación de medianas en esta tabla es marginal por sesión y puede
diferir de las medianas por estratos comunes de los informes anteriores.
No hay fundamento para un selector basado solo en los extremos.
