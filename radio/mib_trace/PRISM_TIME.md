# PRISM · Fase, sesiones y continuidad de los pilotos

[Resumen](PRISM_RESULTS.md) · [Contrastes por calidad](PRISM_QUALITY.md) · [Análisis previo de las colas](PRISM_TAILS.md)

## Entre sesiones con el mismo modo

Se ordenan los reinicios por número de aciertos. Para cada par se
restan las medianas de los grupos comunes, con igual peso para cada
grupo. En control, misma fase, orden y paridad. En datos, además,
asignación, misma geometría y RV. De doce comparaciones posibles por
ruta quedan dos, una por modo.

| Ruta | Más aciertos | Menos aciertos | n+ | n− | Grupos control | Δ C | Δ D | Δ mérito | Δ margen | Grupos datos | Δ T11 | Δ L |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | B3 | A3 | 75 | 68 | 8 | -0,08036 | +0,00546 | +0,02049 | +0,03433 | 8 | +0,10308 | -0,02393 |
| A | A4 | A2 | 52 | 40 | 8 | -0,10417 | +0,02381 | -0,03383 | -0,04810 | 8 | +0,08212 | -0,01820 |
| B | B3 | A3 | 79 | 65 | 8 | -0,08532 | -0,00149 | +0,02639 | +0,07420 | 8 | +0,12256 | -0,03302 |
| B | A2 | A4 | 69 | 67 | 8 | +0,12500 | -0,02133 | +0,02616 | +0,08719 | 8 | -0,04375 | -0,00103 |

Al exigir además el mismo cuarto de la ventana de observación se
obtiene lo siguiente.

| Ruta | Más aciertos | Menos aciertos | n+ | n− | Grupos control | Δ C | Δ D | Δ mérito | Δ margen | Grupos datos | Δ T11 | Δ L |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | B3 | A3 | 75 | 68 | 32 | -0,07887 | +0,00806 | +0,00717 | +0,04018 | 32 | +0,11301 | -0,02457 |
| A | A4 | A2 | 52 | 40 | 32 | -0,09747 | +0,02083 | -0,06596 | -0,08450 | 32 | +0,08627 | -0,02056 |
| B | B3 | A3 | 79 | 65 | 32 | -0,08085 | -0,00074 | +0,01678 | +0,05563 | 32 | +0,12887 | -0,03187 |
| B | A2 | A4 | 69 | 67 | 32 | +0,12078 | -0,00893 | +0,05941 | +0,06605 | 32 | -0,05436 | -0,00393 |

En A subió T11 y bajó L en las dos comparaciones favorables. En B,
B3 tuvo mejor T11 y L que A3. En el otro par, A2 aventajó a A4 por
solo dos aciertos, con T11 menor y L apenas inferior. La sensibilidad
al cuarto de observación mantuvo el signo de ambas diferencias.
Al usar los extremos P10 de T11 y P90 de L, los dos indicadores
apoyan 2/2 en A y 1/2 en B, sin ganar pares frente a las medianas.
Se mantiene al ordenar por la proporción de aciertos entre asignaciones.

## Evolución a igualdad de fase

Entre i e i+48 transcurren aproximadamente 5,76 segundos. Coinciden
fase, orden y paridad. Solo se usan los 80 intentos de comparación
de cada reinicio. La columna de lecturas cuenta ambas, solo primera,
solo segunda y ninguna. Las diferencias son las medianas pareadas
de segunda menos primera. C y D en todos los pares. T11 y L solo
donde ambas recibieron la misma geometría de datos.

| Sesión | Ruta | Pares | Datos | Lecturas | Δ C | Δ D | Δ T11 | Δ L |
|---|---|---:|---:|---|---:|---:|---:|---:|
| A2 | A | 40 | 38 | 12/14/2/12 | -0,04762 | +0,01190 | -0,09735 | +0,02719 |
| A3 | A | 40 | 39 | 28/8/4/0 | -0,02381 | -0,00794 | -0,07210 | +0,01132 |
| A4 | A | 40 | 37 | 15/15/7/3 | -0,03571 | -0,00794 | -0,02910 | +0,02196 |
| B3 | A | 40 | 39 | 35/5/0/0 | -0,03968 | +0,00794 | -0,00040 | +0,04047 |
| Total | A | 160 | 153 | 90/42/13/15 | -0,03175 | +0,00794 | -0,05320 | +0,02196 |
| A2 | B | 40 | 38 | 30/4/5/1 | -0,05159 | +0,03175 | -0,05855 | -0,02170 |
| A3 | B | 40 | 39 | 25/11/4/0 | +0,00397 | +0,00397 | -0,12380 | +0,00431 |
| A4 | B | 40 | 37 | 29/3/6/2 | -0,03571 | -0,00397 | -0,01420 | +0,00754 |
| B3 | B | 40 | 40 | 39/1/0/0 | -0,05952 | +0,00397 | +0,01505 | +0,02614 |
| Total | B | 160 | 154 | 123/19/15/3 | -0,04365 | +0,00794 | -0,02145 | +0,00668 |

B perdió 19 y ganó 15, frente a 42 y 13 de A. La caída mediana de
T11 y el incremento de L son menores en B. En A3 la ruta B pierde
once y solo gana cuatro. La tendencia no identifica una deriva física
por sí misma. Hay variación de calidad entre los cuatro reinicios.

### Resultados por transición

| Sesión | Ruta | Transición | Pares | Datos | Δ C | Δ D | Δ T11 | Δ L |
|---|---|---|---:|---:|---:|---:|---:|---:|
| A2 | A | 00 | 12 | 10 | -0,03968 | 0,02381 | -0,10910 | 0,03530 |
| A2 | A | 01 | 2 | 2 | 0,10317 | 0,01984 | 0,16520 | 0,00145 |
| A2 | A | 10 | 14 | 14 | -0,07143 | 0,01587 | -0,20540 | 0,05623 |
| A2 | A | 11 | 12 | 12 | -0,07937 | -0,01587 | -0,02220 | -0,01225 |
| A3 | A | 01 | 4 | 4 | -0,10317 | -0,06746 | 0,09640 | -0,01139 |
| A3 | A | 10 | 8 | 7 | -0,02778 | 0,05556 | -0,17800 | 0,02825 |
| A3 | A | 11 | 28 | 28 | -0,00397 | -0,00794 | -0,10100 | 0,00980 |
| A4 | A | 00 | 3 | 3 | -0,03968 | -0,10317 | -0,01670 | -0,02984 |
| A4 | A | 01 | 7 | 6 | -0,03175 | -0,03968 | 0,04235 | -0,02253 |
| A4 | A | 10 | 15 | 13 | -0,14286 | 0,03175 | -0,06700 | 0,02442 |
| A4 | A | 11 | 15 | 15 | 0,00000 | -0,03175 | -0,00810 | 0,05470 |
| B3 | A | 10 | 5 | 4 | -0,07143 | 0,03175 | -0,16925 | 0,07609 |
| B3 | A | 11 | 35 | 35 | -0,03175 | 0,00794 | 0,00680 | 0,03869 |
| A2 | B | 00 | 1 | 1 | -0,08730 | 0,00000 | -0,15830 | 0,01195 |
| A2 | B | 01 | 5 | 5 | 0,06349 | 0,03175 | -0,03070 | 0,03578 |
| A2 | B | 10 | 4 | 2 | -0,04762 | 0,05952 | 0,13565 | 0,07130 |
| A2 | B | 11 | 30 | 30 | -0,05952 | 0,03175 | -0,06305 | -0,02227 |
| A3 | B | 01 | 4 | 4 | -0,00794 | 0,00397 | 0,09270 | -0,04191 |
| A3 | B | 10 | 11 | 10 | 0,00794 | 0,05556 | -0,20580 | 0,03012 |
| A3 | B | 11 | 25 | 25 | 0,00000 | 0,00000 | -0,11510 | -0,00853 |
| A4 | B | 00 | 2 | 2 | 0,02381 | -0,00397 | -0,06155 | -0,00769 |
| A4 | B | 01 | 6 | 5 | -0,09921 | -0,07540 | -0,00730 | -0,08616 |
| A4 | B | 10 | 3 | 1 | -0,19048 | 0,04762 | 0,12690 | 0,05076 |
| A4 | B | 11 | 29 | 29 | -0,00794 | 0,00794 | -0,03800 | 0,00956 |
| B3 | B | 10 | 1 | 1 | 0,18254 | 0,18254 | -0,28370 | 0,03198 |
| B3 | B | 11 | 39 | 39 | -0,06349 | 0,00000 | 0,01920 | 0,02507 |

### Presencia de fallos en la secuencia de comparación

Se cuentan las primeras y últimas 40 comparaciones. Las identidades
intermedias están fuera del cómputo. La racha mide fallos consecutivos
en esa secuencia reducida, sin extrapolar al tráfico entre capturas.

| Sesión | Ruta | Primeras | Últimas | Primer fallo PH | Acierto posterior PH | Racha máxima | Última |
|---|---|---:|---:|---:|---:|---:|---|
| A2 | A | 26 | 14 | 11 | 12 | 6 | Válido |
| A2 | B | 34 | 35 | 11 | 12 | 2 | Válido |
| A3 | A | 36 | 32 | 36 | 38 | 4 | Válido |
| A3 | B | 36 | 29 | 36 | 37 | 4 | Agotado |
| A4 | A | 30 | 22 | 11 | 12 | 4 | Agotado |
| A4 | B | 32 | 35 | 11 | 13 | 2 | Válido |
| B3 | A | 40 | 35 | 74 | 75 | 2 | Agotado |
| B3 | B | 40 | 39 | 94 | 95 | 1 | Válido |

## Fases de captura

Las fases 0 y 4 se observaron en A3 y B3. Las fases 2 y 6 en A2 y
A4. La fase determina RV y el modo cambia entre reinicios. No se puede
atribuir a la fase por sí sola el saldo de +23 y +21 en las fases 2
y 6 frente a +1 y 0 en las otras dos. La detección de prefijo coincide
en las dos rutas. En las 124 comparaciones con detección se aceptaron
114 por ruta. Sin detección, A logró 121/196 y B 166/196.

Las diferencias de B menos A en las columnas C, D, T11 y L se
condicionan a igual geometría con cambio de inicio. La columna SIB1
usa todas las comparaciones y el orden ambas, A, B, ninguna.
Los signos son concordancia, oposición, empate y valor indefinido.

| Fase | n | SIB1 | Cambios | Medibles | Δ C | Δ D | Δ T11 | Δ L | Signos C/T11 | Signos D/L |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|
| 0 | 80 | 70/1/2/7 | 38 | 37 | -0,02381 | -0,04762 | 0,02360 | 0,00176 | 17/19/1/0 | 17/19/1/0 |
| 2 | 80 | 47/2/25/6 | 54 | 51 | +0,03968 | -0,01587 | 0,05900 | -0,02651 | 30/20/1/0 | 29/22/0/0 |
| 4 | 80 | 69/3/3/5 | 53 | 53 | +0,01587 | -0,00794 | 0,02490 | -0,00546 | 28/25/0/0 | 26/24/3/0 |
| 6 | 80 | 42/1/22/15 | 46 | 42 | +0,01587 | -0,00794 | 0,04415 | -0,02121 | 21/17/4/0 | 19/21/2/0 |

| Ruta | Fase | Resultado | n | C | D | Mérito | Margen | T11 | L |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| A | 0 | Sin asignación | 2 | 0,49603 | 0,33730 | 0,39320 | 0,22640 | - | - |
| A | 0 | Agotado | 7 | 0,50000 | 0,42857 | 0,58020 | 0,62790 | 0,35930 | 0,40748 |
| A | 0 | Válido | 71 | 0,48413 | 0,38889 | 0,63050 | 0,68690 | 0,53320 | 0,37714 |
| A | 2 | Sin asignación | 2 | 0,34921 | 0,54762 | 0,20375 | 0,05210 | - | - |
| A | 2 | Agotado | 29 | 0,46032 | 0,38095 | 0,46440 | 0,57520 | 0,37090 | 0,43854 |
| A | 2 | Válido | 49 | 0,52381 | 0,40476 | 0,59630 | 0,70260 | 0,47740 | 0,40132 |
| A | 4 | Agotado | 8 | 0,54365 | 0,39683 | 0,60915 | 0,74135 | 0,48000 | 0,42305 |
| A | 4 | Válido | 72 | 0,47619 | 0,38095 | 0,56365 | 0,70010 | 0,54965 | 0,38241 |
| A | 6 | Sin asignación | 3 | 0,61905 | 0,48413 | 0,25800 | 0,10710 | - | - |
| A | 6 | Agotado | 34 | 0,50397 | 0,38492 | 0,64385 | 0,75105 | 0,37690 | 0,43512 |
| A | 6 | Válido | 43 | 0,51587 | 0,38095 | 0,58300 | 0,69820 | 0,50030 | 0,39928 |
| B | 0 | Sin asignación | 1 | 0,53175 | 0,31746 | 0,43630 | 0,34230 | - | - |
| B | 0 | Agotado | 7 | 0,50000 | 0,38095 | 0,60060 | 0,79350 | 0,35130 | 0,40885 |
| B | 0 | Válido | 72 | 0,45238 | 0,38889 | 0,64510 | 0,69260 | 0,54050 | 0,37336 |
| B | 2 | Sin asignación | 2 | 0,38889 | 0,55556 | 0,17280 | 0,09980 | - | - |
| B | 2 | Agotado | 6 | 0,53571 | 0,36905 | 0,49385 | 0,60710 | 0,38695 | 0,38806 |
| B | 2 | Válido | 72 | 0,51587 | 0,38095 | 0,57355 | 0,66290 | 0,49075 | 0,40056 |
| B | 4 | Agotado | 8 | 0,55556 | 0,40873 | 0,57315 | 0,61050 | 0,38950 | 0,42663 |
| B | 4 | Válido | 72 | 0,48413 | 0,36508 | 0,57035 | 0,70665 | 0,55910 | 0,37481 |
| B | 6 | Sin asignación | 3 | 0,54762 | 0,60317 | 0,22240 | 0,10000 | - | - |
| B | 6 | Agotado | 13 | 0,50000 | 0,34921 | 0,66240 | 0,78970 | 0,41520 | 0,41905 |
| B | 6 | Válido | 64 | 0,51587 | 0,38095 | 0,59515 | 0,72260 | 0,48190 | 0,40063 |

## Antigüedad del desplazamiento aplicado

Análisis exploratorio en cambios de inicio. Edad en oportunidades
desde el último prefijo detectado y desplazamiento en muestras. En
A3 las cuatro pérdidas de B ocurrieron con edad uno. Entre las cuatro
sesiones hubo 22 recuperaciones y cinco pérdidas a esa edad. No hay
fundamento para rechazar todo el primer hueco.

| Sesión | Edad | Cambios | SIB1 | Mínimo | Máximo | Medibles | Δ T11 | Δ L |
|---|---|---:|---|---:|---:|---:|---:|---:|
| A2 | 1 | 19 | 4/0/11/4 | 10 | 52 | 18 | 0,09010 | -0,03441 |
| A2 | 2-3 | 16 | 0/0/12/4 | 10 | 52 | 15 | 0,09230 | -0,06344 |
| A2 | 4-7 | 7 | 1/0/6/0 | 22 | 50 | 7 | 0,13960 | -0,11234 |
| A3 | 1 | 21 | 13/4/1/3 | -11 | 36 | 21 | -0,02210 | -0,00127 |
| A3 | 2-3 | 10 | 7/0/0/3 | -11 | 5 | 10 | -0,00355 | 0,00626 |
| A3 | 4-7 | 4 | 3/0/0/1 | -11 | 5 | 4 | 0,04220 | 0,01057 |
| A4 | 1 | 17 | 9/1/7/0 | -10 | 36 | 16 | 0,02595 | -0,00591 |
| A4 | 2-3 | 18 | 12/1/4/1 | -10 | 36 | 16 | 0,04415 | -0,02359 |
| A4 | 4-7 | 17 | 5/1/4/7 | -10 | 36 | 15 | 0,02290 | -0,00352 |
| A4 | 8+ | 6 | 3/0/3/0 | 8 | 36 | 6 | 0,00725 | -0,00181 |
| B3 | 1 | 17 | 14/0/3/0 | -9 | 36 | 16 | 0,01625 | 0,00304 |
| B3 | 2-3 | 15 | 15/0/0/0 | -1 | 36 | 15 | 0,03240 | -0,00330 |
| B3 | 4-7 | 16 | 15/0/1/0 | 6 | 36 | 16 | 0,06400 | -0,02538 |
| B3 | 8+ | 8 | 8/0/0/0 | 7 | 31 | 8 | 0,03560 | -0,02828 |
