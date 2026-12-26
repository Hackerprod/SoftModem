# BUOY · Calidad por sesión y por decisión

[Pregunta](BUOY_PROTOCOL.md) · [Contraste previo en TIDE](BUOY_BASELINE.md) · [Resultado](BUOY_RESULTS.md)

Solo las cinco sesiones admitidas de los dos bloques principales.
Son 400 ocasiones, dos lecturas por ocasión. Las de ambas rutas
comparten la captura. Cada fila tiene 80 ocasiones antes de separar
desenlaces. Las 80 identidades de las cinco sesiones quedan fuera.
T expresa coherencia de referencias y D la dispersión de las
magnitudes de las componentes después de ecualizar. L usa las
cantidades de componentes de D0 y D1 como pesos. La definición
de D es 1 − (Σ|x|)² / (n Σx²). Una componente con signo equivocado
puede tener la misma magnitud. No se infiere EVM ni tasa de error de
bit. Se usan unidades naturales, con redondeo final a cinco decimales.

## Pilotos y dispersión

Las columnas desde T01 a L son medianas de lecturas en la misma
sesión y ruta. Sin asignación no hay bloque de datos para medir.

| Sesión | Ruta | Desenlace | n | T01 | T23 | T11 | D0 | D1 | D11 | L |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A1 | A | Acierto | 62 | 0,51960 | 0,64200 | 0,54890 | 0,39990 | 0,39245 | 0,38995 | 0,40465 |
| A1 | A | Agotamiento | 16 | 0,48315 | 0,52115 | 0,44240 | 0,45840 | 0,46220 | 0,46180 | 0,46082 |
| A3 | A | Acierto | 76 | 0,56970 | 0,68390 | 0,60100 | 0,38390 | 0,34775 | 0,34570 | 0,36732 |
| A3 | A | Agotamiento | 1 | 0,37480 | 0,37410 | 0,61490 | 0,42400 | 0,38270 | 0,36130 | 0,40214 |
| A4 | A | Acierto | 74 | 0,61060 | 0,67575 | 0,63635 | 0,35505 | 0,33470 | 0,33895 | 0,34679 |
| A4 | A | Agotamiento | 1 | 0,57240 | 0,17720 | 0,27020 | 0,37230 | 0,39870 | 0,40040 | 0,38628 |
| B2 | A | Acierto | 79 | 0,60050 | 0,70520 | 0,67870 | 0,36480 | 0,32960 | 0,32530 | 0,34682 |
| B3 | A | Acierto | 47 | 0,52710 | 0,71860 | 0,57940 | 0,37770 | 0,35220 | 0,34780 | 0,36483 |
| B3 | A | Agotamiento | 25 | 0,30130 | 0,37340 | 0,16470 | 0,48990 | 0,44760 | 0,43540 | 0,47002 |
| A1 | B | Acierto | 77 | 0,54420 | 0,68530 | 0,58190 | 0,37660 | 0,37130 | 0,36530 | 0,37368 |
| A1 | B | Agotamiento | 1 | 0,27450 | 0,63770 | 0,34030 | 0,43020 | 0,57580 | 0,60040 | 0,50728 |
| A3 | B | Acierto | 76 | 0,58200 | 0,70520 | 0,61190 | 0,36735 | 0,33450 | 0,33665 | 0,35104 |
| A3 | B | Agotamiento | 1 | 0,37480 | 0,37410 | 0,61490 | 0,42400 | 0,38270 | 0,36130 | 0,40214 |
| A4 | B | Acierto | 73 | 0,60480 | 0,67190 | 0,64880 | 0,35710 | 0,33940 | 0,34190 | 0,34764 |
| A4 | B | Agotamiento | 1 | 0,60630 | 0,33390 | 0,31270 | 0,39850 | 0,38210 | 0,38110 | 0,38982 |
| B2 | B | Acierto | 79 | 0,60240 | 0,70420 | 0,69120 | 0,36000 | 0,32250 | 0,31830 | 0,33918 |
| B3 | B | Acierto | 77 | 0,54970 | 0,72030 | 0,58270 | 0,36480 | 0,33750 | 0,33660 | 0,35233 |
| B3 | B | Agotamiento | 1 | 0,42240 | 0,45320 | 0,41970 | 0,42580 | 0,38670 | 0,37660 | 0,40510 |

Para el contraste entre acierto y agotamiento se exige geometría común
en las dos rutas y estratos de fase, versión de redundancia, geometría,
orden y paridad. Se restan medianas por estrato y se promedia por
igual dentro de sesión y después entre las que cubren ambos desenlaces.
B2 no tuvo agotamientos. En A hubo 16 estratos en cuatro sesiones,
43 agotamientos y 109 aciertos cruzados 262 veces. En B fueron cuatro
estratos en cuatro sesiones, cuatro agotamientos y 36 aciertos con
36 cruces. Los cruces reutilizan observaciones.

| Ruta | Δ T01 | Δ T23 | Δ T11 | Δ D0 | Δ D1 | Δ D11 | Δ L |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | +0,11974 | +0,31929 | +0,21680 | −0,05365 | −0,07098 | −0,06698 | −0,06408 |
| B | +0,16015 | +0,26330 | +0,17235 | −0,03580 | −0,07905 | −0,08315 | −0,06006 |

La fracción favorable para cada indicador, con medio punto por empate y
la misma ponderación, se calcula en el sentido de mayor T y menor D o L.

| Ruta | T01 | T23 | T11 | D0 | D1 | D11 | L |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 0,792 | 0,903 | 0,816 | 0,828 | 0,803 | 0,756 | 0,814 |
| B | 0,889 | 0,833 | 0,861 | 0,861 | 0,889 | 0,889 | 0,917 |

## Control y decisión primaria

Con la geometría de la propia ruta se mide la mediana de todas sus
asignaciones. La ausencia se divide según la búsqueda de tres formatos
del control público en la misma señal.

| Sesión | Ruta | Acierto | Agotado | Sin asignar | Sin candidato | Varios | Único igual | Único distinto | T11 | L |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A1 | A | 62 | 16 | 2 | 0 | 0 | 0 | 2 | 0,52615 | 0,41932 |
| A1 | B | 77 | 1 | 2 | 0 | 0 | 0 | 2 | 0,58115 | 0,37373 |
| A3 | A | 76 | 1 | 3 | 0 | 0 | 0 | 3 | 0,60120 | 0,36766 |
| A3 | B | 76 | 1 | 3 | 0 | 0 | 0 | 3 | 0,61330 | 0,35105 |
| A4 | A | 74 | 1 | 5 | 1 | 0 | 0 | 4 | 0,63580 | 0,34683 |
| A4 | B | 73 | 1 | 6 | 0 | 0 | 0 | 6 | 0,64740 | 0,34840 |
| B2 | A | 79 | 0 | 1 | 0 | 0 | 0 | 1 | 0,67870 | 0,34682 |
| B2 | B | 79 | 0 | 1 | 0 | 0 | 0 | 1 | 0,69120 | 0,33918 |
| B3 | A | 47 | 25 | 8 | 5 | 0 | 0 | 3 | 0,50835 | 0,41036 |
| B3 | B | 77 | 1 | 2 | 1 | 0 | 0 | 1 | 0,58250 | 0,35290 |

Cada columna de desenlace muestra cantidad, mérito mediano y margen
mediano entre las dos mejores correlaciones del selector.

| Sesión | Ruta | Acierto | Agotado | Sin asignación |
|---|---|---|---|---|
| A1 | A | 62 / 0,53385 / 0,64040 | 16 / 0,40175 / 0,43015 | 2 / 0,28445 / 0,40885 |
| A1 | B | 77 / 0,51140 / 0,62930 | 1 / 0,39270 / 0,30520 | 2 / 0,13920 / 0,00655 |
| A3 | A | 76 / 0,53345 / 0,60015 | 1 / 0,67700 / 0,53560 | 3 / 0,19540 / 0,05820 |
| A3 | B | 76 / 0,51900 / 0,51665 | 1 / 0,67700 / 0,53560 | 3 / 0,23420 / 0,04760 |
| A4 | A | 74 / 0,55310 / 0,67495 | 1 / 0,36690 / 0,13660 | 5 / 0,32780 / 0,05630 |
| A4 | B | 73 / 0,54950 / 0,64530 | 1 / 0,41530 / 0,27180 | 6 / 0,28155 / 0,03440 |
| B2 | A | 79 / 0,63720 / 0,79590 | - | 1 / 0,25860 / 0,26080 |
| B2 | B | 79 / 0,67570 / 0,79940 | - | 1 / 0,14670 / 0,15900 |
| B3 | A | 47 / 0,54000 / 0,59750 | 25 / 0,43800 / 0,50750 | 8 / 0,32180 / 0,11285 |
| B3 | B | 77 / 0,55620 / 0,60780 | 1 / 0,71020 / 0,71090 | 2 / 0,19855 / 0,11975 |

En la comparación acierto menos ausencia se controló por sesión,
fase, orden y paridad, promediando igual los estratos y las sesiones.
Se repitió con la detección de prefijo en la clave, sin exigir
geometría a las ausencias. En ambos cálculos las dos diferencias
fueron positivas en los cinco reinicios de cada ruta.

| Ruta | Prefijo en la clave | Estratos | Aciertos comunes | Ausencias cubiertas | Δ mérito | Δ margen |
|---|---|---:|---:|---:|---:|---:|
| A | No | 16 | 122 | 19/19 | +0,28961 | +0,43373 |
| A | Sí | 16 | 62 | 19/19 | +0,26859 | +0,39388 |
| B | No | 11 | 96 | 14/14 | +0,35683 | +0,57552 |
| B | Sí | 11 | 58 | 14/14 | +0,34618 | +0,56368 |

## Fase, orden y referencia de inicio

Las tres divisiones corresponden a los mismos datos. Orden 1 significa
que B se ejecutó primero. Prefijo 1 indica detección actual.
Mérito y margen de cada grupo se presentan como medianas.

| Ruta | División | Valor | n | Aciertos | Agotados | Sin asignar | Mérito en acierto | Margen en acierto | Mérito sin asignar | Margen sin asignar |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | Fase | 0 | 120 | 88 | 25 | 7 | 0,51505 | 0,59760 | 0,26020 | 0,05820 |
| A | Fase | 2 | 80 | 78 | 1 | 1 | 0,55225 | 0,69385 | 0,45920 | 0,78500 |
| A | Fase | 4 | 120 | 97 | 17 | 6 | 0,54000 | 0,64570 | 0,30340 | 0,17305 |
| A | Fase | 6 | 80 | 75 | 0 | 5 | 0,60630 | 0,75240 | 0,26720 | 0,05630 |
| A | Orden | 0 | 200 | 168 | 23 | 9 | 0,55020 | 0,68150 | 0,26720 | 0,12290 |
| A | Orden | 1 | 200 | 170 | 20 | 10 | 0,56525 | 0,65880 | 0,26955 | 0,10060 |
| A | Prefijo | 0 | 262 | 205 | 42 | 15 | 0,54650 | 0,65810 | 0,26720 | 0,14750 |
| A | Prefijo | 1 | 138 | 133 | 1 | 4 | 0,57560 | 0,68220 | 0,21590 | 0,03440 |
| B | Fase | 0 | 120 | 115 | 3 | 2 | 0,50910 | 0,57070 | 0,11980 | 0,03245 |
| B | Fase | 2 | 80 | 79 | 1 | 0 | 0,57200 | 0,70700 | - | - |
| B | Fase | 4 | 120 | 115 | 0 | 5 | 0,54320 | 0,61770 | 0,20550 | 0,04760 |
| B | Fase | 6 | 80 | 73 | 0 | 7 | 0,62040 | 0,75240 | 0,26720 | 0,05630 |
| B | Orden | 0 | 200 | 188 | 3 | 9 | 0,53945 | 0,62820 | 0,12920 | 0,05820 |
| B | Orden | 1 | 200 | 194 | 1 | 5 | 0,56775 | 0,65875 | 0,29590 | 0,04760 |
| B | Prefijo | 0 | 262 | 249 | 3 | 10 | 0,54320 | 0,62240 | 0,21985 | 0,05825 |
| B | Prefijo | 1 | 138 | 133 | 1 | 4 | 0,57560 | 0,68220 | 0,21590 | 0,03440 |

## Entre reinicios completos

Hay cuatro parejas observables de las 12 previstas por ruta dentro del
mismo modo. Se comparan las medianas de cada estrato en el sentido de
más contra menos aciertos en el calendario. En A las cuatro parejas
tuvieron distinto número de aciertos. En 32 estratos comunes la sesión
con más éxitos tuvo mayor T11 en 4/4 y menor L en 3/4. Ambas mejoras
se observaron en 3/4. Al añadir el cuarto temporal se cubrieron 128
estratos y se conservaron los tres conteos.

En B hubo un empate y tres comparaciones con 24 estratos comunes.
T11 favoreció a la de más aciertos en 1/3, L en 2/3 y ambas en
1/3. Con cuarto temporal hubo 96 estratos y los mismos conteos.
Las sesiones se reutilizan. Las diferencias entre sesiones en B
son menos consistentes que en las mismas muestras.

## Evolución de cada ruta

Se contrasta cada posición de la secuencia de 80 con la misma fase
5,76 s después en la otra mitad. Primera pérdida y vuelta usan el
índice PH. La racha se refiere al máximo de pérdidas consecutivas
en esa secuencia sin identidades. No describe lo ocurrido entre
capturas. En A1 y B3 de la ruta A la última pérdida quedó censurada.

| Sesión | Ruta | Primeras 40 | Últimas 40 | Primer fallo | Vuelta | Racha | Última posición |
|---|---|---:|---:|---:|---:|---:|---|
| A1 | A | 36 | 26 | 18 | 19 | 6 | Agotamiento |
| A1 | B | 37 | 40 | 22 | 23 | 1 | Válida |
| A3 | A | 37 | 39 | 10 | 11 | 1 | Válida |
| A3 | B | 37 | 39 | 10 | 11 | 1 | Válida |
| A4 | A | 38 | 36 | 15 | 16 | 3 | Válida |
| A4 | B | 36 | 37 | 15 | 16 | 2 | Válida |
| B2 | A | 40 | 39 | 75 | 76 | 1 | Válida |
| B2 | B | 40 | 39 | 75 | 76 | 1 | Válida |
| B3 | A | 37 | 10 | 49 | 50 | 9 | Sin candidato |
| B3 | B | 39 | 38 | 51 | 52 | 1 | Válida |
