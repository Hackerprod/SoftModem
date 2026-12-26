# SEVEN · Renovar el canal en el símbolo 7

[Plan previo](SEVEN_PROTOCOL.md) · [Mediciones por fase y resultado](SEVEN_QUALITY.md) · [Integridad y diagnóstico](SEVEN_INTEGRITY.md) · [Antecedentes](SEVEN_BASELINE.md)

**Control técnico FAIL, 1/2. No se abrieron las dos series de cuatro
reinicios.** En el único control completo, el cambio recuperó tres
mensajes y perdió tres sobre las mismas 80 oportunidades. No se cambia
el receptor de referencia. La repetibilidad y la magnitud están sin
evaluar. La recepción sostenida y el enlace bidireccional siguen abiertos.

## Qué se midió en el ESP32-S3

El 26 de diciembre de 2026, de 13:33:21 a 13:34:22 UTC, se realizaron
los dos controles previstos. Se mantuvieron los algoritmos previos de
sincronización, ponderación y decisión de SIB1 de difusión pública.
Ambas rutas parten de la misma posición y de las mismas muestras. A
conserva el canal de datos. B combina las referencias de los puertos 0
y 1 de s7 con la estimación previa a partes iguales. Usa esa mezcla en
los símbolos de datos desde s8. Los pilotos de s11 se reservan para
comparar ambas predicciones.

| Control | Modo e inversión | Sondeos recibidos | Registros Y1 / C1 / F1 | Resultado |
|---|---|---:|---|---|
| 1 | 2, 0 | 2/4 | 0 / 0 / 0 | Veto por sintaxis de los contadores PROBE |
| 2 | 3, 0 | 4/4 | 208 / 96 / 32 | Íntegro, 104 posiciones |

El primer control terminó con `Malformed PROBE counters`. El
registro disponible no demuestra un fallo de señal ni permite saber
si la placa llegó a completar las lecturas. No se sustituyó ni se
convirtió en 80 fallos de radio. Sol D confirmó el veto. En el segundo
control se verificaron las dos rondas de copias y sus enlaces. Las
ocho posiciones de calibración tuvieron tres aciertos y cinco
agotamientos. Las 16 identidades, ocho sin intervención y ocho con
intervención en los dos recorridos, coincidieron en todas las medidas.
Ocho se leyeron y ocho agotaron las iteraciones.

| Posiciones del segundo control | Ambas válidas | Solo A | Solo B | Ninguna | A | B |
|---|---:|---:|---:|---:|---:|---:|
| Fase 2 y RV2 | 32 | 1 | 1 | 6 | 33/40 | 33/40 |
| Fase 6 y RV1 | 27 | 2 | 2 | 9 | 29/40 | 29/40 |
| Comparaciones | 59 | 3 | 3 | 15 | 62/80 | 62/80 |
| Identidades separadas | 8 | 0 | 0 | 8 | 8/16 | 8/16 |
| Total posterior a calibración | 67 | 3 | 3 | 23 | 70/96 | 70/96 |

En las 80 comparaciones hubo 77 asignaciones en ambas rutas, 77
cambios efectivos de B y tres ausencias comunes en PH28, 29 y 102.
En 12 asignaciones se agotó el decodificador en las dos rutas. No
se incorporan estas cifras a las de las series principales. Cada fase
está ligada a su versión de redundancia. La comparación no separa
el efecto causal de la fase.

## Qué explica la diferencia

A igualdad de captura, la mediana de T11 subió 0,00340 y la de L
bajó 0,00238. T11 mejoró en 40/77 y L en 48/77. En fase 2 el cambio
mediano de T11 fue −0,03330 y en fase 6 fue +0,05100. Al mirar solo
los 12 agotamientos comunes, T11 subió 0,02450 mientras L aumentó
0,00106. Mejorar una de estas medidas no garantiza validar el bloque.

Entre las primeras 40 comparaciones y las últimas 40, cada ruta pasó
de 37 aciertos a 25. En el último cuarto A obtuvo 5/20 y B 7/20. Al
emparejar posiciones de igual fase, orden y paridad separadas por
5,76 s, se conservaron 37 asignaciones de igual geometría. La dispersión
inicial D0 aumentó en mediana 0,03030 en ambas rutas. La dispersión
total aumentó 0,03609 con A y 0,03360 con B. El deterioro también está
presente en símbolos anteriores a la intervención. Un control no basta
para saber si se repite ni cuál es su causa.

## Duración y decisión

En la secuencia de 96 posiciones, incluidas las identidades, el primer
fallo tras PH8 fue PH28 en ambas y el primer acierto posterior PH31.
La racha común más larga de aciertos duró 22 lecturas entre PH34 y
PH55, a 120 ms de intervalo. La mayor racha de pérdidas fue de siete
en A y seis en B. Ambas terminaron con PH103 agotado. Como no se
registró una posición posterior, se desconoce la duración final de la
pérdida. Las identidades alternan la intervención por diseño, de modo
que estas rachas describen la observación y no una variante uniforme.

Se observaron 96 de 286 oportunidades a 40 ms en unos 11,4 s.
No hay medida independiente del seguimiento continuo. La consulta de
eventos del operador para el intervalo devolvió cero eventos y no
indicaba sesión de datos. No se intentó el registro en la red.
El paso siguiente es localizar cuándo cambia la calidad inicial y
contrastar la relación con la dispersión tardía y las pérdidas por
sesión, conservando todos los vetos.
