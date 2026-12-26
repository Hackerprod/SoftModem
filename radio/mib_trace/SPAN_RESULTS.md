# Pilotos reservados al final de la lectura

[Plan antes de medir](SPAN_PROTOCOL.md) · [Contraste EPOCH](EPOCH_RESULTS.md) · [Cálculos](span_metrics.py)

EPOCH detectó que la actualización de los puertos 0 y 1 en el símbolo
11 reducía algo la dispersión de los datos, pero empeoraba la mediana de
la predicción de referencia en los dos grupos alternos. En este ciclo
todos los pilotos de ese símbolo se dejan para evaluar la predicción.
No se renueva el canal con ellos. Se mantienen las dos actualizaciones
anteriores, en los símbolos 4 y 8. En la geometría habitual, los dos
tonos de borde usan un vecino del mismo segmento y los otros 22 usan dos.
Se conservan el control original y los criterios estrictos de lectura.

Este ensayo mide el conjunto sobre la misma señal frente a estimaciones
crudas. Una diferencia entre los porcentajes de EPOCH y SPAN puede
reflejar efectos de sesión. Para conocer el efecto aislado de ajustar en
s11 sobre la dispersión se conserva el contraste en sombra de EPOCH.

## Qué se comprueba antes de usar los resultados de una misma FFT

La función de transformación rápida trabaja sobre la misma posición,
las mismas palabras de la captura y la misma corrección de frecuencia
en las dos hipótesis de control. Se conservan durante la inspección solo
sus 600 tonos activos en cada uno de los símbolos 1, 0 y 2. Se repite
el cálculo completo en la ruta de comprobación y se comparan los tonos
ya convertidos a coma flotante. El tratamiento posterior de los pilotos,
las secuencias y los votos se realiza por separado. El diseño prevé prestar
7.200 de los 9.152 bytes del decodificador una vez que termina la
lectura y borrarlos en la placa. La PC recibe contadores agregados.


## Primera comprobación en placa, SPANCHECK

**FAIL de activación.** Registro inicial (`spancheck.json`, archivo local) e
imagen (`spancheck.bin`, archivo local). Dos reinicios completos de 96, con 384 copias
Y1 válidas. La ruta original inspeccionó las 192 parejas de subtramas.
El bloque que se pretendía prestar no estuvo disponible en ninguna.
Se registraron 192 errores, cero escrituras, cero lecturas, cero
borrados del banco y **cero de 345.600 comparaciones**. Cero diferencias
con ese denominador carece de valor. No se activó la reutilización.
Se conservaron los dos reinicios sin sustituirlos.

El tipo de decodificador ocupa 9.152 bytes. En los dos arranques se
registraron 26.704 bytes libres y un bloque libre máximo de 7.680 al
terminar la inicialización. La implementación admite que la reserva
independiente no exista porque puede decodificar desde su espacio de
trabajo ordinario. El préstamo exige además una alineación de 16 bytes.
Los contadores no distinguen directamente puntero nulo de desalineación.

La comparación de pilotos se recibió sin depender de ese préstamo.
Las 16 oportunidades de calibración tuvieron asignación y cinco fueron
válidas. Tras calibrar hubo 166 asignaciones y 10 ausencias, con 3.984
pilotos reservados en el símbolo 11. Medianas B menos A en D0 −0,02915,
D1 −0,04635, T01 +0,1447, T23 +0,06935, T11 +0,07295 y D11 −0,0456.
Se observaron 20 y 38 primeras lecturas válidas sobre 44 por ruta, y 38
y 42 parejas válidas. Hubo 188/190 intervalos de dos pasos. Estas cifras
son descriptivas y quedan fuera del ensayo de selección de ocho reinicios.
La consulta aparte a Monogoto no encontró sesión, tráfico ni nuevos
eventos entre las 06:18:38 y las 06:19:15 UTC del 26 de diciembre.
El proveedor no intervino en la medición de pilotos.


Sol D reprodujo las dos unidades generadas y las 384 copias del
transporte desde el registro. Los máximos del control alternativo
fueron 0,174843 y 0,197168. Hubo 1.920 y 2.064 pilotos reservados,
incluidos 160 y 172 extremos. El total de componentes finales fue
30.720 y 33.024. Mejoraron ambas medidas T11 y D11 en 119/166
asignaciones. **PASS de telemetría y controles de señal, FAIL del
préstamo de memoria.** Véase el [plan sucesor](RESERVE_PROTOCOL.md).

### Contraste de calidad dentro de los dos reinicios

Medianas B menos A sobre las mismas muestras. Lecturas A y B en ese
orden, 22 parejas programadas por ruta y reinicio. Los aciertos tras
calibrar incluyen las lecturas combinadas, las primeras nunca las usan.

| Sesión | Asignaciones | ΔD0 | ΔD1 | ΔT01 | ΔT23 | ΔT11 | ΔD11 | Primeras | Parejas | Válidas | Saltos |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 80 | −0,01685 | −0,04365 | +0,13675 | +0,09275 | +0,077 | −0,04585 | 8 y 17 | 18 y 20 | 21 y 33 | 2 |
| 2 | 86 | −0,04 | −0,0481 | +0,15205 | +0,04455 | +0,06205 | −0,0441 | 12 y 21 | 20 y 22 | 28 y 39 | 0 |
| Total o mediana | 166 | −0,02915 | −0,04635 | +0,1447 | +0,06935 | +0,07295 | −0,0456 | 20 y 38 | 38 y 42 | 49 y 72 | 2 |

En la primera ruta hubo 204 comparaciones entre primeras lecturas
válidas y fallidas a igualdad de fase, reinicio, asignación, RV, K y
CFI. T11 y D11 ordenaron favorablemente al acierto a la vez en 105, solo
D11 en 45, solo T11 en 35 y ninguna en 19. En la segunda ruta, sobre
72 comparaciones, las cifras fueron 38, 13, 12 y 9. No hay indicios
suficientes en esta muestra pequeña para resolver de forma consistente
los desacuerdos entre ambas medidas. Las parejas de comparación comparten
observaciones. El análisis se reproduce con
`python -B scratch_pairs.py spancheck.json`.
