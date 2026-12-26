# TIDE · Referencia de inicio y calidad de recepción

## Por qué comparar sobre la misma señal

La diferencia retrospectiva descrita en [el protocolo](TIDE_PROTOCOL.md)
podía deberse al momento del barrido. En PACED se tomaron las asignaciones
sin detección de prefijo pero con antecedente de las siete sesiones
admitidas, sin identidades programadas. Se comparó el grupo con último
desplazamiento inferior a −20 con el de −20..+12. Quedaron aparte
las 16 asignaciones de más de +12. Se igualaron sesión, fase, RV,
geometría, orden y paridad. En cada estrato con ambos grupos se restó
al primero el segundo. Se promediaron los estratos dentro de cada
sesión y luego las sesiones a partes iguales. Los cambios de calidad
son diferencias de medianas. El de fallos expresa puntos porcentuales.

| Filtros adicionales | Sesiones | Estratos | Inferior / dentro | Δ fallos W | Δ T11 | Δ L |
|---|---:|---:|---:|---:|---:|---:|
| Ninguno | 4 | 31 | 99 / 86 | +70,28 | −0,1510 | +0,0729 |
| Edad de referencia | 4 | 42 | 67 / 57 | +68,40 | −0,1484 | +0,0795 |
| Cuarto temporal | 3 | 5 | 5 / 5 | +22,22 | −0,0647 | +0,0328 |
| Edad y cuarto | 1 | 2 | 2 / 2 | −50,00 | +0,1245 | −0,0435 |

La edad se agrupó en 1, 2–3, 4–7 y 8 o más intervalos. Los dos
últimos estratos son de A3 y solo aportan cuatro observaciones.
La asociación entre pérdida de calidad y desplazamiento puede incluir
el efecto del tiempo. Este análisis exploratorio no fija ningún
parámetro ni incorpora las observaciones antiguas al contraste nuevo.

## Contraste físico nuevo

Se aplica el desplazamiento íntegro de la última detección en B
cuando falta el prefijo actual, sin acumularlo, en la misma captura
en que A usa el inicio nominal. Estas franjas son descriptivas. Los
sitios con un prefijo utilizable o sin antecedente están fuera de
esta tabla. De los 334 usos del antecedente, seis valen cero.

| Antecedente | Total | Aceptaciones A / B | Asignaciones 11/10/01/00 | Agotados A / B | A / B con edad 1 o 2 |
|---|---:|---:|---:|---:|---:|
| Menor que −20 | 81 | 58 / 80 | 79/1/1/0 | 22 / 0 | 36 / 51 de 52 |
| −20 a +12 | 253 | 241 / 246 | 239/3/8/3 | 1 / 1 | 139 / 142 de 145 |
| Mayor que +12 | 0 | — | — | — | — |

En el grupo inferior hay 58/0/22/1 decisiones conjuntas en orden
11/10/01/00. En el segundo hay 238/3/8/4. Con asignación y geometría
comunes se calculan las medianas por ruta y las medianas de los
cambios pareados por separado. T11 mayor y L menor son favorables.

| Grupo | Pares | T11 A → B | Δ T11 | T11 sube | L A → B | Δ L | L baja |
|---|---:|---:|---:|---:|---:|---:|---:|
| Menor que −20 | 79 | 0,52880 → 0,63750 | +0,09160 | 65 | 0,42324 → 0,35454 | −0,05909 | 66 |
| −20 a +12 | 239 | 0,58650 → 0,59930 | +0,00040 | 122 | 0,36581 → 0,35334 | −0,00669 | 163 |

De los 22 agotamientos de A del grupo inferior, 21 son del reinicio
B3 y uno de A4. Al restringir la segunda fila a sus 234 cambios
efectivos comparables las diferencias medianas son +0,00255 y
−0,00721. No hay medidas por encima de +12.

## Edad y signo en los 328 cambios efectivos

| Edad en pasos o signo | Cambios | A / B aceptados | Geometría común | Δ T11 | Δ L |
|---|---:|---:|---:|---:|---:|
| 1 | 124 | 109 / 123 | 121 | +0,01180 | −0,01115 |
| 2 o 3 | 108 | 99 / 104 | 103 | +0,02020 | −0,01378 |
| 4 a 7 | 75 | 67 / 73 | 70 | +0,00455 | −0,01156 |
| 8 o más | 21 | 19 / 21 | 19 | +0,03480 | −0,03185 |
| Negativo | 293 | 261 / 287 | 280 | +0,01710 | −0,01732 |
| Positivo | 35 | 33 / 34 | 33 | −0,00250 | −0,00128 |

Rango observado de −58 a +8 muestras y edad de 1 a 16 pasos.
Con desplazamiento positivo T11 mejoró en 16/33 y L en 17/33.
El saldo se concentra en desplazamientos negativos y un reinicio.
Los datos no permiten seleccionar una edad ni un signo óptimos.
