# Entre sesiones con las mismas fases

[Diseño TWIN](TWIN_PROTOCOL.md) · [Comparación inicial](PILOT_SESSIONS.md)

## Contraste descriptivo previo

En el diseño TWIN las lecturas se observan de forma individual y
espaciada. La pregunta adicional es si la calidad de las referencias y
la dispersión permiten distinguir también los reinicios completos que
tienen más aceptaciones de los que tienen menos, a igualdad de modo
y bloque. No se extraen criterios de producción de este diagnóstico.

Usar exclusivamente los dos bloques principales previstos. Dar cuenta
de cualquier veto. Separar los resultados de U y W y excluir las
identidades. En cada bloque y modo se comparan los reinicios 1 y 3
o 2 y 4. Son cuatro cruces de sesiones por método en el diseño íntegro.
No comparar bloques entre sí para elegir mejores capturas. Dentro de
cada reinicio, publicar las aceptaciones de cada ruta en las 80
comparaciones previstas y la cobertura de asignaciones. Informar
también si alguna de las rutas tuvo cero fallos con asignación y si
hubo o no reinicios con 80 aceptaciones. No confundirlo con una
medición continua sobre todos los períodos de emisión.

Comparar los reinicios por la diferencia entre sus **tasas sobre
asignaciones fiables**. Al haber 80 observaciones previstas por
reinicio y 10 por combinación de fase, paridad y orden, se presenta
también el contraste sobre lo programado por separado. Si cambia
el orden por ausencias, indicarlo. Los grupos con empate no reciben
una dirección. Informar por reinicio las medianas de T01, T23, T11,
P11B, D0, D1, D11, L, C y R en esas mismas asignaciones, con éxitos
y fallos incluidos. No condicionar una mediana a la decisión que se
pretende predecir. Se esperan mayores T, P11B, C y R y menores D y L
donde la tasa sea mayor. Contar resultados favorables, contrarios y
empates. Una medida no definida se informa aparte sin imputación.

Como contraste de composición de la señal, emparejar los estratos
comunes dentro de cada cruce de sesiones. Cada estrato requiere
misma fase, RV, geometría, K, CFI, paridad y orden. En cada estrato
restar tasas de aceptación y medianas de cada indicador de calidad.
Después, promediar las diferencias dando igual peso a cada estrato
compartido. Mostrar cuántos estratos se compararon, cambios de
dirección y empates. No presentar posiciones reutilizadas como
réplicas independientes.

El contraste se calcula si los ocho reinicios de diagnóstico son
admitidos. Si hay algún veto, conservar como descripción los cruces
completos e indicar los que faltan. El control de dos reinicios, en
modos distintos, nunca sustituye un reinicio de los bloques. No se
ajustan pesos, umbrales ni criterios de selección por este resultado.


## Evolución durante cada reinicio

Se añade una comprobación temporal antes de recibir los controles.
En las once sesiones continuas de [TWIN_PHASE](TWIN_PHASE.md)
se comparó la primera lectura de PH i con la primera de PH i+48
para i par entre 8 y 54. La distancia es de 1,92 segundos. La fase y
la paridad coinciden, se exigen ambas asignaciones fiables y la misma
geometría. Las dos lecturas se evalúan sin suma. Los ocho primeros
pasos de calibración quedan fuera.

| Sesión | Pares / 24 | Cambio neto de aciertos | Δ T11 | Δ D1 | Δ L |
|---|---:|---:|---:|---:|---:|
| CONFIRMHOLD 1 | 24 | 0 | −0,08345 | −0,01080 | −0,01058 |
| CONFIRMHOLD 2 | 23 | −12 | −0,01330 | +0,02040 | +0,04451 |
| CONFIRMHOLD 3 | 21 | +1 | −0,02400 | −0,00470 | −0,00244 |
| CONFIRMHOLD 4 | 24 | −4 | −0,03150 | +0,02975 | +0,01585 |
| ANGLE A1 | 23 | +5 | +0,02150 | −0,01300 | −0,00252 |
| ANGLE A2 | 24 | 0 | +0,04330 | −0,04425 | −0,03275 |
| ANGLE A3 | 23 | −10 | −0,06120 | +0,02680 | +0,01417 |
| ANGLE A4 | 23 | 0 | +0,01150 | +0,00910 | +0,02086 |
| ANGLE B1 | 22 | +4 | +0,04590 | −0,02250 | −0,02171 |
| ANGLE B2 | 24 | 0 | +0,00495 | +0,01360 | +0,00703 |
| ANGLE B3 | 24 | −2 | +0,02685 | +0,01190 | +0,00151 |

Las diferencias de indicadores son las medianas de las diferencias
por posición, final menos inicial. Se observaron 259 asignaciones
iniciales y 260 posteriores, 255 de las 264 parejas con ambas. En esas
255 se pasó de 227 aceptaciones a 209, 40 pérdidas y 22 recuperaciones.
El saldo total negativo se concentra en pocas sesiones. En siete hubo
un cambio neto, en cuatro bajó y en tres subió. Por tanto no se puede
inferir un deterioro progresivo común a todos los reinicios.

| Indicador | Cambio favorable en la lectura aceptada de 62 pares discordantes | Dirección de la diferencia mediana acorde con la de los aciertos en 7 sesiones |
|---|---:|---:|
| T01 | 41 | 6 |
| T23 | 41 | 6 |
| T11 | 39 | 5 |
| D0 | 52 | 6 |
| D1 | 55 | 7 |
| D11 | 49 | 6 |
| L | 56 | 7 |

Para TWIN comparar PH i con i+48 para todos los i de 8 a 55
salvo las identidades. La separación nominal es de 5,76 segundos.
Se exigen misma fase, paridad, RV, orden y geometría, excluyendo las
ausencias de asignación del análisis de símbolos y contando también
los pares previstos y perdidos. No se comparan dos tramas consecutivas.
Son 40 comparaciones temporales previstas por reinicio principal con la
misma señal para U y W. Informar ambos cambios netos, discordancias e
indicadores por separado. No sumarlos como muestras distintas ni dar un
signo a reinicios con saldo nulo. Conservar las exclusiones anteriores.
