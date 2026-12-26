# PACED · Deterioro durante el barrido y detección del prefijo

[Informe principal](PACED_RESULTS.md) · [Calidad](PACED_PILOTS.md) · [Contraste previsto](TWIN_SESSIONS.md) · [Predicción anterior](MIDPOINT_PREFIX.md)

## Evolución manteniendo fase, RV, geometría, paridad y orden

Se emparejan dos observaciones físicas de la misma sesión separadas por
48 posiciones (5,76 s). Son 40 parejas previstas por sesión principal.
De 320 programadas quedan 280 tras el veto. Hay 270 asignaciones de
confianza iniciales y 271 posteriores, con ambas disponibles en 261.
También se excluyen las identidades de la comparación de métodos. La
tabla muestra el cambio neto en aciertos y la mediana de los cambios de
calidad por pareja. Un número positivo en L significa mayor dispersión.

| Sesión | Pares | Δ U | Δ W | Δ T11 | Δ D0 | Δ D1 | Δ L |
|---|---:|---:|---:|---:|---:|---:|---:|
| A1 | 38 | +1 | +2 | +0,01120 | −0,00355 | −0,01750 | −0,00994 |
| A3 | 32 | −9 | −14 | −0,13525 | +0,04735 | +0,05485 | +0,05256 |
| A4 | 40 | −2 | 0 | −0,03720 | +0,00935 | +0,01480 | +0,01264 |
| B1 | 34 | −20 | −19 | −0,10285 | +0,04810 | +0,06570 | +0,06423 |
| B2 | 40 | −17 | −15 | −0,06690 | +0,03455 | +0,05530 | +0,04527 |
| B3 | 40 | −4 | 0 | +0,00485 | +0,01545 | +0,02040 | +0,02695 |
| B4 | 37 | −8 | −9 | +0,02690 | +0,01390 | +0,00170 | +0,01265 |

U pasó de 221 a 162 aciertos, con 80 pérdidas y 21 recuperaciones.
W pasó de 247 a 192, con 60 pérdidas y cinco recuperaciones. En las
101 discrepancias de U, T11 y L favorecieron a la lectura correcta
86 y 98 veces. En las 65 discrepancias de W fueron 60 y 60. El saldo
de aciertos de U coincide en dirección con la mediana de L en 7/7
y el de W en 5/5 reinicios con diferencia. Con T11 fueron 5/7 y 4/5.

## Desglose exploratorio de los fallos por tiempo

Solo las dobles asignaciones fiables, aun si no existe pareja temporal.
Cada cuarto abarca 24 índices del programa original de 96. Una
asignación ausente no recibe calidad. Los reinicios no se concatenan.

| Índices PH | Asignaciones | Fallos U | Fallos W | Con prefijo | Fallos W sin prefijo | Mediana T11 | Mediana L |
|---|---:|---:|---:|---:|---:|---:|---:|
| 8–31 | 135 | 14 | 2 | 49 | 2 | 0,60220 | 0,35759 |
| 32–55 | 135 | 28 | 13 | 62 | 11 | 0,62320 | 0,36799 |
| 56–79 | 136 | 39 | 17 | 59 | 17 | 0,58290 | 0,37104 |
| 80–103 | 135 | 67 | 57 | 47 | 53 | 0,51820 | 0,41331 |

En la primera mitad, 15/270 fallos W. En la segunda, 74/271, de
ellos 70/165 en ausencia de prefijo y 4/106 con prefijo. En B2 hubo
16 de sus 17 fallos en el último cuarto y en B4, 10 de sus 12.
La mediana por sesión oculta estos cambios.

## Detección del prefijo cíclico

Con detección se usó la estimación de inicio y sin ella el nominal.
Las etiquetas siguientes indican detección de prefijo sin condicionar
a la aceptación del mensaje. Las columnas de la derecha comparan
lecturas dentro de la misma sesión. Se presenta la diferencia en puntos
porcentuales de aceptación W con prefijo menos sin prefijo. Cada estrato
común vale lo mismo e iguala fase, RV, paridad, geometría y orden.
En la última columna se exige también el mismo cuarto temporal.

| Sesión | Fallos W con detección | Fallos W sin ella | T11 con / sin | L con / sin | Δ W ajustado | Δ W por cuarto |
|---|---:|---:|---|---|---:|---:|
| A1 | 2/36 | 2/42 | 0,5744 / 0,5172 | 0,3829 / 0,3738 | −3,9 | 0,0 |
| A3 | 4/30 | 31/42 | 0,6058 / 0,4177 | 0,3843 / 0,4452 | +61,8 | +62,5 |
| A4 | 0/14 | 0/66 | 0,6717 / 0,6246 | 0,3413 / 0,3491 | 0,0 | 0,0 |
| B1 | 0/16 | 21/58 | 0,6318 / 0,5709 | 0,3444 / 0,4036 | +37,5 | +30,8 |
| B2 | 0/29 | 17/51 | 0,6858 / 0,5909 | 0,3185 / 0,3910 | +35,6 | +26,9 |
| B3 | 0/55 | 0/25 | 0,6176 / 0,5758 | 0,3519 / 0,3769 | 0,0 | 0,0 |
| B4 | 0/37 | 12/40 | 0,6156 / 0,5049 | 0,3560 / 0,4081 | +30,4 | +27,5 |
| Agregado | 6/217 | 83/324 | 0,6210 / 0,5681 | 0,3588 / 0,3824 | +23,1 | +21,1 |

Las dos diferencias agregadas dan el mismo peso a cada sesión. Se
disponen de 53 y 108 estratos comparables. Con primer y segundo tramo
por separado quedan 87 estratos y +23,3 puntos. El contraste puede
reflejar calidad intrínseca de la señal o un efecto de la corrección
temporal. Una señal de mejor calidad facilita por sí misma la
detección del prefijo.

En las 261 parejas de 5,76 s, cada dígito siguiente se refiere a
detección del prefijo, no a la decisión U o W.

| Antes y después | Pares | Aciertos W antes / después | Pérdidas | Recuperadas | Δ T11 | Δ L |
|---|---:|---|---:|---:|---:|---:|
| Sí, sí | 51 | 51 / 49 | 2 | 0 | +0,01720 | −0,02412 |
| Sí, sin | 54 | 52 / 30 | 24 | 2 | −0,08880 | +0,06416 |
| Sin, sí | 52 | 49 / 51 | 0 | 2 | +0,03745 | −0,01956 |
| Sin, sin | 104 | 95 / 62 | 34 | 1 | −0,10505 | +0,03658 |

## Qué podía saberse antes del fallo

Se repitió el análisis de MIDPOINT_PREFIX solo en el tramo posterior a
la calibración de cada reinicio. Se usaron todas las detecciones
anteriores, aun en posiciones de identidad o sin asignación, sin mezclar
sesiones. Error absoluto medio por sesión en posiciones a 15,36 MHz,
después promedio de los siete reinicios.

| Predicciones | n | Cero | Última | Mediana previa | Sesiones con mejora sobre cero, última / mediana |
|---|---:|---:|---:|---:|---:|
| Toda detección salvo la primera | 255 | 17,462 | 4,853 | 8,928 | 6 / 7 |
| Reaparición tras un hueco | 119 | 17,924 | 4,745 | 9,505 | 6 / 7 |

En las 324 dobles lecturas fiables sin detección hay 322 con
antecedente y dos sin él. En 778 cruces con diferente magnitud de
mediana previa en el mismo estrato, la mayor coincidió en W con fallo
frente a acierto en 248, empate en 522 y dirección contraria en ocho.
En U fueron 276, 451 y 51. Con la misma ponderación de estratos y
sesiones, las puntuaciones fueron 0,64003 para fallo W, 0,64938
para fallo U, 0,69560 para L mayor, 0,68194 para D1 mayor, 0,68451
para D11 mayor y 0,65745 para T11 menor. Esta relación puede cambiar
con la distancia temporal entre muestras.

En A3, B1, B2 y B4, la mediana de la última corrección firmada antes de
un fallo W sin detección fue −41, −37, −44 y −38. En sus aciertos sin
detección fue −20, −15, −15,5 y −15. A1 dio +9,5 frente a +10. A4 y
B3 no tuvieron fallos W. Predecir el siguiente prefijo observado no
demuestra dónde caía el verdadero inicio en un hueco. Hay que comparar
la misma señal con y sin conservación de la última corrección válida.
