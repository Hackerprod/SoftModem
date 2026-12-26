# TIDE · Sesión, fase y continuidad

[Resultado](TIDE_RESULTS.md) · [Protocolo](TIDE_PROTOCOL.md)

## Medianas de las lecturas asignadas

En las 80 comparaciones por sesión, sin filtrar por aceptación. Las
filas A y B pertenecen a las dos rutas de cada reinicio. Una lectura
sin asignación no tiene medidas de calidad del bloque de datos.

| Sesión y ruta | n | T01 | T23 | T11 | D0 | D1 | D11 | L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A1 A | 79 | 0,56430 | 0,68170 | 0,60650 | 0,37310 | 0,35630 | 0,35220 | 0,36175 |
| A1 B | 79 | 0,56510 | 0,69850 | 0,61680 | 0,36170 | 0,33870 | 0,34250 | 0,35389 |
| A2 A | 78 | 0,53635 | 0,63185 | 0,58920 | 0,37760 | 0,36470 | 0,36790 | 0,37264 |
| A2 B | 79 | 0,55400 | 0,69290 | 0,62800 | 0,35020 | 0,34030 | 0,33960 | 0,34924 |
| A3 A | 78 | 0,51180 | 0,69510 | 0,63475 | 0,37390 | 0,34725 | 0,34705 | 0,36440 |
| A3 B | 79 | 0,52430 | 0,70860 | 0,63650 | 0,36990 | 0,34270 | 0,34710 | 0,35889 |
| A4 A | 79 | 0,53450 | 0,67340 | 0,58610 | 0,37850 | 0,36770 | 0,36980 | 0,37700 |
| A4 B | 79 | 0,55100 | 0,69020 | 0,60220 | 0,36470 | 0,35790 | 0,34970 | 0,36208 |
| B2 A | 73 | 0,57470 | 0,68400 | 0,63130 | 0,38480 | 0,36500 | 0,35630 | 0,37360 |
| B2 B | 77 | 0,57290 | 0,68240 | 0,62070 | 0,37730 | 0,35280 | 0,35100 | 0,36550 |
| B3 A | 79 | 0,54700 | 0,59470 | 0,57570 | 0,39450 | 0,38910 | 0,37740 | 0,39291 |
| B3 B | 77 | 0,57270 | 0,66100 | 0,62100 | 0,35800 | 0,33760 | 0,33360 | 0,35454 |
| B4 A | 78 | 0,55870 | 0,63845 | 0,57165 | 0,36340 | 0,34205 | 0,33840 | 0,35289 |
| B4 B | 79 | 0,56200 | 0,64380 | 0,56440 | 0,36150 | 0,33990 | 0,33920 | 0,35104 |

## Diferencias dentro de sesión

Se comparan fases 4 menos 0 o 6 menos 2. La columna de aciertos da
primero la fase inferior y después la superior, 40 por fase. La
diferencia de proporciones usa el calendario completo. Calidad solo
sobre geometría común a las dos rutas. Las diferencias de medianas se
promedian por igual sobre cuatro estratos de orden y paridad cubiertos
en cada reinicio admitido. Fase y versión de redundancia son inseparables.

| Sesión y ruta | Fase | Aciertos | Δ tasa | Δ T01 | Δ T23 | Δ T11 | Δ D0 | Δ D1 | Δ D11 | Δ L |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A1 A | 4-0 | 38 / 40 | 0,05 | +0,04646 | -0,06245 | +0,04247 | -0,01663 | +0,00786 | +0,00665 | -0,00250 |
| A1 B | 4-0 | 39 / 39 | 0,0 | +0,04659 | -0,07801 | +0,05708 | -0,02105 | -0,00376 | -0,01213 | -0,01266 |
| A2 A | 6-2 | 39 / 39 | 0,0 | +0,10182 | +0,03990 | +0,07630 | -0,00770 | -0,00190 | +0,00436 | -0,01047 |
| A2 B | 6-2 | 39 / 40 | 0,025 | +0,09641 | +0,00526 | +0,08965 | -0,00517 | +0,00385 | +0,00056 | -0,00503 |
| A3 A | 4-0 | 39 / 39 | 0,0 | -0,04059 | -0,07464 | -0,01250 | -0,00841 | -0,00854 | -0,01466 | -0,00423 |
| A3 B | 4-0 | 40 / 39 | -0,025 | -0,05631 | -0,06381 | -0,00777 | -0,00386 | -0,00164 | -0,00854 | -0,00427 |
| A4 A | 6-2 | 39 / 39 | 0,0 | +0,10331 | -0,09323 | +0,02156 | -0,00202 | -0,00836 | -0,00251 | -0,00528 |
| A4 B | 6-2 | 39 / 40 | 0,025 | +0,10625 | -0,06692 | +0,02406 | -0,00024 | -0,01208 | -0,01981 | -0,00579 |
| B2 A | 6-2 | 38 / 35 | -0,075 | +0,06690 | -0,04440 | +0,03751 | -0,02174 | +0,00124 | -0,00121 | -0,01398 |
| B2 B | 6-2 | 39 / 38 | -0,025 | +0,06611 | -0,02775 | +0,01686 | -0,01850 | -0,00153 | -0,00165 | -0,00888 |
| B3 A | 4-0 | 30 / 28 | -0,05 | -0,03835 | -0,10433 | +0,08275 | +0,00821 | +0,04115 | +0,03334 | +0,02650 |
| B3 B | 4-0 | 38 / 39 | 0,025 | -0,02747 | -0,01106 | +0,05209 | -0,01585 | +0,00450 | +0,00465 | -0,01203 |
| B4 A | 6-2 | 38 / 40 | 0,05 | +0,01945 | -0,07630 | -0,03771 | +0,00240 | +0,01259 | +0,00300 | +0,00586 |
| B4 B | 6-2 | 39 / 40 | 0,025 | +0,02491 | -0,07175 | -0,04114 | +0,00278 | +0,01436 | +0,00740 | +0,00940 |

## Entre sesiones del mismo bloque y modo

Diferencias de medianas final menos inicial por estrato de la ruta
correspondiente, con ocho estratos comunes de ocho. El informe conserva
también los de aceptación y agotamiento separados. B1 está vetado, de
modo que no se estima B3 menos B1 ni se sustituye con el otro bloque.

| Contraste | Ruta | n inicial / final | Δ T01 | Δ T23 | Δ T11 | Δ D0 | Δ D1 | Δ D11 | Δ L |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| A3−A1 | A | 78/78 | −0,03406 | +0,00702 | +0,01239 | +0,00074 | −0,00010 | +0,00608 | −0,00156 |
| A3−A1 | B | 78/78 | −0,03444 | −0,00063 | +0,00228 | −0,00146 | +0,01011 | +0,01574 | +0,00743 |
| A4−A2 | A | 78/79 | +0,02644 | +0,03214 | −0,01182 | +0,00056 | +0,00736 | +0,00901 | +0,00922 |
| A4−A2 | B | 78/79 | +0,01954 | −0,01288 | −0,04129 | +0,01536 | +0,01775 | +0,01394 | +0,01265 |
| B4−B2 | A | 72/78 | −0,00279 | −0,01936 | −0,06918 | −0,02513 | −0,02244 | −0,02231 | −0,02355 |
| B4−B2 | B | 72/78 | −0,01065 | −0,02544 | −0,06249 | −0,01896 | −0,00888 | −0,01221 | −0,01322 |

B4 tiene más aciertos que B2 con menor T11 y menor dispersión.
Ni la sesión con más lecturas ni una fase aislada permiten definir
un umbral de calidad.

## Pérdida y recuperación observada

Los índices son PH. Cada racha cuenta la máxima serie de pérdidas
dentro de la secuencia mostrada. La siguiente posición en la tabla
de 80 puede estar separada por identidades. Se ven los índices de la
primera pérdida y de la primera aceptación posterior. En ambas tablas
PH103 fue válido en 6/7 de A y en 7/7 de B. La pérdida final de A en
B3 está censurada al terminar. Un intervalo omitido no se rellena.

### Ochenta comparaciones

| Sesión | Válidas A | Primer fallo y vuelta A | Racha de fallos A | Válidas B | Primer fallo y vuelta B | Racha de fallos B |
|---|---:|---|---:|---:|---|---:|
| A1 | 78 | 40 a 41 | 1 | 78 | 29 a 30 | 1 |
| A2 | 78 | 71 a 72 | 1 | 79 | 86 a 87 | 1 |
| A3 | 78 | 74 a 75 | 1 | 79 | 97 a 98 | 1 |
| A4 | 78 | 91 a 94 | 1 | 79 | 96 a 97 | 1 |
| B2 | 73 | 15 a 16 | 2 | 77 | 15 a 16 | 1 |
| B3 | 58 | 55 a 58 | 7 | 77 | 41 a 42 | 1 |
| B4 | 78 | 40 a 41 | 1 | 79 | 82 a 83 | 1 |

### Noventa y seis posiciones con identidades

| Sesión | Válidas A | Primer fallo y vuelta A | Racha de fallos A | Válidas B | Primer fallo y vuelta B | Racha de fallos B |
|---|---:|---|---:|---:|---|---:|
| A1 | 94 | 40 a 41 | 1 | 94 | 29 a 30 | 1 |
| A2 | 93 | 57 a 58 | 1 | 94 | 57 a 58 | 1 |
| A3 | 94 | 74 a 75 | 1 | 95 | 97 a 98 | 1 |
| A4 | 94 | 91 a 92 | 1 | 95 | 96 a 97 | 1 |
| B2 | 88 | 15 a 16 | 2 | 92 | 15 a 16 | 1 |
| B3 | 70 | 55 a 56 | 6 | 89 | 41 a 42 | 2 |
| B4 | 94 | 40 a 41 | 1 | 95 | 82 a 83 | 1 |

## Las mismas fases 5,76 segundos después

40 parejas por sesión con idénticos fase, RV y orden dentro de la
sesión. En A, 242 éxitos dobles, 33 pérdidas, cuatro recuperaciones y
una doble pérdida. De las 264 parejas asignadas en ambos tiempos,
262 éxitos pasan a 243. Mediana de ΔT11 −0,01555 y de ΔL +0,01704.
En B son 268, siete, cinco y cero. Entre 269 parejas con asignación
en ambos tiempos, 268 éxitos pasan a 269. Medianas +0,00820 y +0,00528.

| Sesión | A inicio / final de 40 | B inicio / final de 40 |
|---|---|---|
| A1 | 39 / 39 | 38 / 40 |
| A2 | 40 / 38 | 40 / 39 |
| A3 | 40 / 38 | 40 / 39 |
| A4 | 40 / 38 | 40 / 39 |
| B2 | 38 / 35 | 38 / 39 |
| B3 | 39 / 19 | 39 / 38 |
| B4 | 39 / 39 | 40 / 39 |

Sobre 102 pares sin prefijo detectado en ninguno de ambos momentos,
A pasa de 99 a 82 y B de 99 a 102. De los 74 pares que lo pierden,
A pasa de 74 a 64 y B de 74 a 71. En los 61 que lo recuperan, ambos
pasan de 59 a 58. En los 43 con detección doble pasan de 43 a 42.
El barrido espaciado no demuestra continuidad a 40 ms.
