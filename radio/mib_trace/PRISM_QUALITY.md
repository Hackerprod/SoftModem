# PRISM · Comparación de pilotos y símbolos entre aciertos y fallos

[Resumen](PRISM_RESULTS.md) · [Fase y tiempo](PRISM_TIME.md) · [Definiciones](PRISM_PROTOCOL.md)

En el canal de datos T11 compara la predicción con el piloto tardío.
L combina D0 y D1 ponderando por la cantidad de componentes en cada
mitad. D11 ya forma parte de la segunda mitad y no se cuenta dos
veces. L mide dispersión de las magnitudes de componentes QPSK. El
signo puede ser erróneo incluso con magnitudes perfectas. No se midió
EVM respecto de una secuencia de datos transmitida conocida.

En el canal de control C mide la coherencia de 16 parejas de
estimaciones complejas próximas a los cuatro grupos de elementos.
D resume la variación de magnitudes tras ecualizar 16 símbolos. Son
medidas distintas de T11 y L, con cuantización de 1/126. Mérito es
la correlación elegida y margen su ventaja frente a la segunda.

## Medianas en las 320 comparaciones por ruta

| Ruta | Resultado | n | C ausente | D ausente | C | D | Mérito | Margen | T11 | L |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | Sin asignación | 7 | 0 | 0 | 0,46032 | 0,42857 | 0,27690 | 0,10710 | - | - |
| A | Agotado | 78 | 0 | 0 | 0,50000 | 0,38889 | 0,59110 | 0,67690 | 0,38305 | 0,43392 |
| A | Válido | 235 | 0 | 0 | 0,49206 | 0,38889 | 0,58590 | 0,69830 | 0,51500 | 0,38848 |
| B | Sin asignación | 6 | 0 | 0 | 0,48413 | 0,57143 | 0,22400 | 0,11595 | - | - |
| B | Agotado | 34 | 0 | 0 | 0,52381 | 0,38095 | 0,59110 | 0,71725 | 0,39155 | 0,41418 |
| B | Válido | 280 | 0 | 0 | 0,49603 | 0,38095 | 0,58315 | 0,69950 | 0,51680 | 0,38705 |

La dispersión de **control** es prácticamente igual en aciertos y
agotamientos. La diferencia observada en **datos** subsiste tras
separar los reinicios. A falta de asignación no hay T11 ni L.

| Sesión | Ruta | Resultado | n | T01 | T23 | T11 | D0 | D1 | D11 | L |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A2 | A | Acierto | 40 | 0,46640 | 0,55670 | 0,46370 | 0,39690 | 0,39365 | 0,39240 | 0,39672 |
| A2 | A | Agotamiento | 38 | 0,38930 | 0,34305 | 0,28740 | 0,46360 | 0,45175 | 0,44480 | 0,46489 |
| A3 | A | Acierto | 68 | 0,39450 | 0,61240 | 0,48555 | 0,39625 | 0,38355 | 0,37845 | 0,38901 |
| A3 | A | Agotamiento | 11 | 0,39570 | 0,56810 | 0,39650 | 0,39930 | 0,40940 | 0,41130 | 0,41289 |
| A4 | A | Acierto | 52 | 0,46165 | 0,54520 | 0,50615 | 0,40945 | 0,39840 | 0,40145 | 0,40201 |
| A4 | A | Agotamiento | 25 | 0,42650 | 0,59390 | 0,44180 | 0,41900 | 0,42020 | 0,41690 | 0,41840 |
| B3 | A | Acierto | 75 | 0,50200 | 0,65390 | 0,58200 | 0,37620 | 0,35180 | 0,35280 | 0,36498 |
| B3 | A | Agotamiento | 4 | 0,52080 | 0,48305 | 0,38700 | 0,43655 | 0,40025 | 0,38180 | 0,42305 |
| A2 | B | Acierto | 69 | 0,46130 | 0,57210 | 0,47090 | 0,40370 | 0,39410 | 0,38760 | 0,40187 |
| A2 | B | Agotamiento | 9 | 0,38570 | 0,49770 | 0,44480 | 0,40420 | 0,38340 | 0,41340 | 0,39222 |
| A3 | B | Acierto | 65 | 0,39130 | 0,61150 | 0,49950 | 0,39740 | 0,37870 | 0,37610 | 0,38915 |
| A3 | B | Agotamiento | 14 | 0,36740 | 0,56410 | 0,36905 | 0,41465 | 0,41765 | 0,43070 | 0,41566 |
| A4 | B | Acierto | 67 | 0,47710 | 0,56120 | 0,50440 | 0,39980 | 0,38260 | 0,38350 | 0,39855 |
| A4 | B | Agotamiento | 10 | 0,38860 | 0,62410 | 0,40955 | 0,44540 | 0,40110 | 0,40325 | 0,41873 |
| B3 | B | Acierto | 79 | 0,50700 | 0,67010 | 0,59850 | 0,36980 | 0,35170 | 0,34280 | 0,35969 |
| B3 | B | Agotamiento | 1 | 0,57810 | 0,69120 | 0,29870 | 0,40280 | 0,36740 | 0,37530 | 0,38406 |

## Acierto menos ausencia de asignación

Comparación dentro del mismo reinicio, fase, orden de lectura y
paridad. Se resta la mediana de los fallos de la de los aciertos
en cada grupo con ambos desenlaces. Se concede el mismo peso a cada
grupo y, para el resumen de cada ruta, a cada reinicio con soporte.
Se incluyen todas las ausencias con candidato único discrepante.
No hubo ausencias con candidato coincidente, sin candidato o con
varios candidatos en las comparaciones admitidas.

| Sesión | Ruta | Grupos | Aciertos | Fallos con par / total | Δ C | Δ D | Δ mérito | Δ margen |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A2 | A | 2 | 7 | 2/2 | -0,04960 | -0,13095 | +0,31575 | +0,62938 |
| A3 | A | 1 | 8 | 1/1 | -0,03175 | +0,11905 | +0,08800 | +0,26105 |
| A4 | A | 3 | 17 | 3/3 | +0,07672 | -0,11905 | +0,38530 | +0,59057 |
| B3 | A | 1 | 8 | 1/1 | -0,08333 | +0,06349 | +0,30850 | +0,61650 |
| 4 ses. | A | 7 | 40 | 7/7 | -0,02199 | -0,01687 | +0,27439 | +0,52437 |
| A2 | B | 2 | 16 | 2/2 | -0,08730 | -0,31548 | +0,40365 | +0,61935 |
| A3 | B | 1 | 8 | 1/1 | -0,04365 | +0,03968 | +0,10505 | +0,26740 |
| A4 | B | 3 | 27 | 3/3 | +0,08466 | -0,16931 | +0,39950 | +0,59997 |
| B3 | B | 0 | 0 | 0/0 | - | - | - | - |
| 3 ses. | B | 6 | 51 | 6/6 | -0,01543 | -0,14837 | +0,30273 | +0,49557 |

Faltaron contrapartes para 195 de 235 aciertos A y 229 de 280 B.
Los 13 fallos tienen contraparte. Mérito y margen favorecieron los
aciertos en los cuatro reinicios comparables de A y los tres de B.
C solo lo hizo en uno por ruta. Una correlación baja con las palabras
es compatible con varios mecanismos físicos.

### Al exigir además igual estado de detección del prefijo

| Sesión | Ruta | Grupos | Aciertos | Fallos con par / total | Δ C | Δ D | Δ mérito | Δ margen |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A2 | A | 1 | 3 | 1/2 | -0,30159 | -0,19841 | +0,29410 | +0,47910 |
| A3 | A | 1 | 5 | 1/1 | +0,02381 | +0,19048 | +0,13740 | +0,27910 |
| A4 | A | 3 | 8 | 3/3 | +0,11376 | -0,13624 | +0,28645 | +0,47780 |
| B3 | A | 1 | 6 | 1/1 | -0,08333 | +0,07540 | +0,30325 | +0,55385 |
| 4 ses. | A | 6 | 22 | 6/7 | -0,06184 | -0,01720 | +0,25530 | +0,44746 |
| A2 | B | 2 | 5 | 2/2 | -0,15873 | -0,27579 | +0,30505 | +0,37160 |
| A3 | B | 1 | 5 | 1/1 | +0,02381 | +0,19048 | +0,13740 | +0,27910 |
| A4 | B | 3 | 19 | 3/3 | +0,05291 | -0,18783 | +0,40120 | +0,64047 |
| B3 | B | 0 | 0 | 0/0 | - | - | - | - |
| 3 ses. | B | 6 | 29 | 6/6 | -0,02734 | -0,09105 | +0,28122 | +0,43039 |

Quedan sin contraparte 213 aciertos A y una ausencia A, además de
251 aciertos B. Se conserva el signo favorable del mérito y margen
en todos los reinicios comparables.

## Acierto menos agotamiento con asignación

Se añade igualdad de geometría y redundancia RV. Los pesos son los
mismos que para las ausencias. Un valor positivo de T y uno negativo
de D o L indican mejor calidad en las lecturas válidas.

| Sesión | Ruta | Grupos | Aciertos | Fallos con par / total | Δ C | Δ D | Δ mérito | Δ margen | Δ T01 | Δ T23 | Δ T11 | Δ D0 | Δ D1 | Δ D11 | Δ L |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A2 | A | 8 | 40 | 38/38 | +0,07540 | +0,01240 | +0,06651 | +0,18710 | +0,05669 | +0,20436 | +0,17376 | -0,06444 | -0,04543 | -0,04064 | -0,05518 |
| A3 | A | 7 | 58 | 11/11 | -0,00454 | -0,05329 | -0,01158 | -0,04677 | +0,00083 | +0,08222 | +0,06421 | -0,01363 | -0,03501 | -0,04550 | -0,02213 |
| A4 | A | 8 | 52 | 25/25 | +0,08333 | +0,00099 | +0,07477 | +0,05211 | +0,06041 | +0,02624 | +0,06718 | -0,00947 | -0,02254 | -0,02508 | -0,01714 |
| B3 | A | 4 | 35 | 4/4 | -0,01885 | -0,00992 | +0,10290 | +0,21025 | +0,03655 | +0,14196 | +0,18802 | -0,05535 | -0,07057 | -0,06846 | -0,06527 |
| 4 ses. | A | 27 | 185 | 78/78 | +0,03384 | -0,01245 | +0,05815 | +0,10067 | +0,03862 | +0,11370 | +0,12330 | -0,03572 | -0,04339 | -0,04492 | -0,03993 |
| A2 | B | 7 | 59 | 9/9 | +0,01304 | +0,03175 | +0,03182 | +0,09434 | +0,04882 | +0,12301 | +0,02054 | -0,00775 | -0,03341 | -0,04239 | -0,01816 |
| A3 | B | 8 | 65 | 14/14 | -0,00794 | -0,00149 | -0,04731 | -0,08789 | -0,02578 | +0,11248 | +0,12893 | -0,02361 | -0,03724 | -0,04661 | -0,02830 |
| A4 | B | 4 | 30 | 10/10 | -0,02183 | -0,01488 | -0,11045 | -0,10935 | +0,09639 | -0,05411 | +0,14153 | -0,05259 | -0,03404 | -0,02357 | -0,04250 |
| B3 | B | 1 | 9 | 1/1 | -0,09524 | -0,17460 | +0,15770 | +0,40690 | -0,05130 | -0,00240 | +0,28370 | +0,00450 | -0,05040 | -0,04280 | -0,03198 |
| 4 ses. | B | 20 | 163 | 34/34 | -0,02799 | -0,03981 | +0,00794 | +0,07600 | +0,01703 | +0,04474 | +0,14367 | -0,01986 | -0,03877 | -0,03884 | -0,03023 |

Todos los agotamientos tuvieron contraparte. Se quedaron fuera
50 aciertos en A y 117 en B. La separación fue mayor en T11
que en T01 en ambas rutas. En las cuatro sesiones las dos rutas
tuvieron T11 más alto y L más baja en los aciertos. El contraste
B3 en B depende de un solo agotamiento.

### Al exigir además igual estado de detección del prefijo

| Sesión | Ruta | Grupos | Aciertos | Fallos con par / total | Δ C | Δ D | Δ mérito | Δ margen | Δ T01 | Δ T23 | Δ T11 | Δ D0 | Δ D1 | Δ D11 | Δ L |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A2 | A | 5 | 15 | 16/38 | +0,09048 | -0,00476 | +0,14157 | +0,23164 | +0,01260 | +0,14666 | +0,08187 | -0,03509 | -0,01586 | -0,01413 | -0,02796 |
| A3 | A | 9 | 36 | 11/11 | -0,03968 | -0,05688 | +0,00121 | -0,02227 | +0,02521 | +0,09999 | +0,05466 | -0,01790 | -0,03797 | -0,04704 | -0,02949 |
| A4 | A | 9 | 35 | 25/25 | +0,08245 | -0,01014 | +0,01997 | -0,01446 | +0,07448 | +0,03471 | +0,06249 | -0,00866 | -0,02408 | -0,02293 | -0,01624 |
| B3 | A | 4 | 22 | 4/4 | -0,01687 | -0,00694 | +0,10761 | +0,24044 | +0,03541 | +0,13553 | +0,16720 | -0,06150 | -0,06970 | -0,06201 | -0,06831 |
| 4 ses. | A | 27 | 108 | 56/78 | +0,02910 | -0,01968 | +0,06759 | +0,10884 | +0,03693 | +0,10422 | +0,09156 | -0,03079 | -0,03690 | -0,03653 | -0,03550 |
| A2 | B | 8 | 38 | 9/9 | +0,03175 | +0,02034 | +0,06086 | +0,11024 | +0,04556 | +0,11191 | +0,00119 | -0,02531 | -0,04300 | -0,04307 | -0,02847 |
| A3 | B | 10 | 37 | 14/14 | -0,03056 | +0,01230 | -0,01581 | -0,08596 | -0,01065 | +0,13995 | +0,11846 | -0,01444 | -0,03476 | -0,04840 | -0,02774 |
| A4 | B | 5 | 22 | 10/10 | -0,02619 | -0,02857 | -0,15028 | -0,23726 | +0,12957 | -0,03288 | +0,12933 | -0,04779 | -0,03798 | -0,02678 | -0,04162 |
| B3 | B | 1 | 2 | 1/1 | -0,08730 | -0,11905 | +0,21725 | +0,48480 | -0,08960 | -0,00380 | +0,28540 | -0,02550 | -0,05910 | -0,05175 | -0,04329 |
| 4 ses. | B | 24 | 99 | 34/34 | -0,02808 | -0,02875 | +0,02800 | +0,06796 | +0,01872 | +0,05380 | +0,13359 | -0,02826 | -0,04371 | -0,04250 | -0,03528 |

Quedan sin contraparte 127 aciertos y 22 agotamientos en A y 181
aciertos en B. La conclusión sobre el signo de T11 y L se mantiene
en los cuatro reinicios de cada ruta.

## Diferencia B menos A en la misma captura

Se muestran cambios efectivos del inicio y, de ellos, los medibles
por igualdad de geometría y asignación doble. Resultado 01 significa
que solo B aceptó. Cada cuaterna de signos cuenta en orden concordancia,
oposición, empate en al menos una medida y valor indefinido. Se omiten
filas sin cambios efectivos. Las diferencias son medianas pareadas en
el subconjunto medible.

| Sesión | Resultado | Cambios | Medibles | Signos C/T11 | Signos D/L | Δ C | Δ D | Δ T11 | Δ L |
|---|---|---:|---:|---|---|---:|---:|---:|---:|
| A2 | 00 | 8 | 7 | 5/2/0/0 | 3/4/0/0 | +0,07937 | +0,01587 | 0,12780 | -0,05085 |
| A2 | 01 | 29 | 28 | 14/12/2/0 | 18/9/1/0 | +0,03571 | -0,05159 | 0,09530 | -0,05501 |
| A2 | 11 | 5 | 5 | 3/2/0/0 | 3/2/0/0 | +0,01587 | -0,01587 | 0,09100 | 0,01541 |
| A3 | 00 | 7 | 7 | 3/4/0/0 | 1/6/0/0 | +0,05556 | -0,06349 | -0,02980 | 0,00070 |
| A3 | 01 | 1 | 1 | 0/1/0/0 | 1/0/0/0 | -0,09524 | -0,06349 | 0,06250 | -0,01522 |
| A3 | 10 | 4 | 4 | 0/4/0/0 | 2/2/0/0 | +0,01984 | -0,05952 | -0,08280 | -0,02554 |
| A3 | 11 | 23 | 23 | 13/10/0/0 | 8/14/1/0 | -0,01587 | +0,00794 | -0,00040 | 0,00868 |
| A4 | 00 | 8 | 7 | 3/4/0/0 | 3/4/0/0 | +0,01587 | +0,00794 | 0,02290 | 0,00995 |
| A4 | 01 | 18 | 16 | 9/7/0/0 | 8/7/1/0 | +0,00794 | -0,01587 | 0,05180 | -0,02288 |
| A4 | 10 | 3 | 1 | 1/0/0/0 | 0/1/0/0 | +0,06349 | -0,01587 | 0,02330 | 0,03415 |
| A4 | 11 | 29 | 29 | 16/10/3/0 | 13/16/0/0 | +0,00794 | -0,00794 | 0,02860 | -0,01670 |
| B3 | 01 | 4 | 3 | 3/0/0/0 | 1/1/1/0 | +0,10317 | +0,03175 | 0,06420 | -0,03868 |
| B3 | 11 | 52 | 52 | 26/25/1/0 | 30/20/2/0 | -0,01587 | -0,01984 | 0,02955 | -0,00606 |
| Total | 00 | 23 | 21 | 11/10/0/0 | 7/14/0/0 | +0,04762 | +0,00794 | 0,02370 | 0,00070 |
| Total | 01 | 52 | 48 | 26/20/2/0 | 28/17/3/0 | +0,03571 | -0,02778 | 0,08025 | -0,04610 |
| Total | 10 | 7 | 5 | 1/4/0/0 | 2/3/0/0 | +0,02381 | -0,03175 | -0,03130 | -0,02306 |
| Total | 11 | 109 | 109 | 58/47/4/0 | 54/52/3/0 | -0,00794 | -0,00794 | 0,02670 | -0,00507 |

Hubo concordancia C/T11 en 96/183 y D/L en 91/183. Con 81 y 86
oposiciones respectivamente y seis empates en cada relación, los
indicadores de control no sustituyen a los de datos. Entre los 53
pares en los que cambió la aceptación con igual geometría, T11
favoreció al que acertó en 43 y L en 45. Se seleccionó el conjunto
por el desenlace de ambas rutas, por lo que esos recuentos no
equivalen al rendimiento de una regla de selección prospectiva.
