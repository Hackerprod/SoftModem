# SEVEN · Pilotos y distorsión en el control técnico completo

[Decisión del ciclo](SEVEN_RESULTS.md) · [Plan anterior a la captura](SEVEN_PROTOCOL.md)

Las tablas son una descripción del segundo control. El primero no
llegó a entregar la telemetría necesaria. No hay contraste entre
reinicios con SEVEN. Las 16 identidades y las ocho posiciones de
calibración quedan fuera de las 80 comparaciones. Una ausencia no
tiene medidas de datos. Cada ruta perdió tres asignaciones.

T01 y T23 describen la coherencia temporal de los pilotos de cada
par de puertos. T11 compara la predicción con los pilotos reservados
del símbolo 11. D0 y D1 expresan la dispersión de las magnitudes de
las componentes QPSK tras ecualizar cada mitad. D11 mide la cola,
incluida en D1. L combina D0 y D1 por el número de componentes de
cada mitad con aritmética racional antes de presentar la cifra.
Esta dispersión ignora el signo y se desconoce el símbolo transmitido.
No es una medida de EVM ni de tasa de error de bits.

## Calidad de las magnitudes ecualizadas y de los pilotos

| Ruta | Desenlace | n | T01 | T23 | T11 | D0 | D1 | D11 | L |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | Válido | 62 | 0,41010 | 0,64405 | 0,47745 | 0,39985 | 0,37810 | 0,37295 | 0,39465 |
| A | Agotado | 15 | 0,48330 | 0,58700 | 0,43930 | 0,41910 | 0,40260 | 0,39860 | 0,41316 |
| B | Válido | 62 | 0,41010 | 0,64405 | 0,48190 | 0,39985 | 0,37805 | 0,37785 | 0,39425 |
| B | Agotado | 15 | 0,48330 | 0,59510 | 0,45840 | 0,41640 | 0,39760 | 0,39060 | 0,40896 |

| Ruta | Estratos con contraste | Válidos | Agotados | Cruces | Resumen | T01 | T23 | T11 | D0 | D1 | D11 | L |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| A | 7 | 53 | 15 | 112 | Separación | 0,28827 | 0,65476 | 0,69260 | 0,61777 | 0,67985 | 0,69005 | 0,64838 |
| A | 7 | 53 | 15 | 112 | Diferencia | -0,03465 | +0,05020 | +0,03080 | -0,02070 | -0,03780 | -0,04100 | -0,02706 |
| B | 8 | 62 | 15 | 112 | Separación | 0,29353 | 0,63852 | 0,49095 | 0,64459 | 0,64856 | 0,61632 | 0,65129 |
| B | 8 | 62 | 15 | 112 | Diferencia | -0,07287 | +0,03198 | +0,04215 | -0,02520 | -0,02195 | -0,01515 | -0,02807 |

Los grupos se forman dentro del mismo reinicio, fase, RV, orden,
paridad y geometrías de ambas rutas. Solo participan los que tienen
tanto aciertos como agotamientos. Se compara cada acierto con cada
agotamiento del grupo. Se puntúa con uno si el acierto tiene mayor
coherencia o menor dispersión, con medio si hay empate y con cero
en caso contrario. Se promedia dentro de cada grupo y luego entre
grupos con igual peso. La diferencia es la mediana entre grupos
de la mediana de aciertos menos la mediana de agotamientos de cada
grupo. Los 112 cruces por ruta comparten observaciones.

La dispersión L separó los aciertos en sentido favorable con A y B.
El piloto T11 lo hizo con A. Con B dio 0,491. La mediana de las
diferencias y la proporción de cruces favorables son estadísticas
distintas. Nueve aciertos de A carecieron de un agotamiento comparable.

## Comparación dentro de cada captura

Los dígitos corresponden a la aceptación de A y B. Para los signos,
las tres cifras indican mejora, empate y deterioro de B. Se considera
favorable mayor T11 y menor L. Cada Δ es la mediana de B menos A
por posición asignada. La edad se mide en intervalos de observación
sin prefijo desde su detección anterior. El ajuste se mide frente
al inicio nominal. Los subgrupos se superponen.

| Subgrupo | 11 | 10 | 01 | 00 | n medido | Signos T11 | Signos L | ΔT11 | ΔD1 | ΔD11 | ΔL |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| Conjunto de C2 | 59 | 3 | 3 | 15 | 77 | 40/0/37 | 48/0/29 | +0,00340 | -0,00450 | -0,00200 | -0,00238 |
| Resultado 00 | 0 | 0 | 0 | 15 | 12 | 7/0/5 | 5/0/7 | +0,02450 | +0,00200 | +0,00090 | +0,00106 |
| Resultado 01 | 0 | 0 | 3 | 0 | 3 | 2/0/1 | 2/0/1 | +0,01940 | -0,00080 | -0,01210 | -0,00042 |
| Resultado 10 | 0 | 3 | 0 | 0 | 3 | 2/0/1 | 3/0/0 | +0,03330 | -0,01610 | -0,01230 | -0,00852 |
| Resultado 11 | 59 | 0 | 0 | 0 | 59 | 29/0/30 | 38/0/21 | -0,00310 | -0,00510 | -0,00090 | -0,00270 |
| Fase 2 | 32 | 1 | 1 | 6 | 38 | 12/0/26 | 21/0/17 | -0,03330 | -0,00245 | +0,00450 | -0,00130 |
| Fase 6 | 27 | 2 | 2 | 9 | 39 | 28/0/11 | 27/0/12 | +0,05100 | -0,00740 | -0,00930 | -0,00392 |
| Primero A | 29 | 1 | 1 | 9 | 38 | 21/0/17 | 23/0/15 | +0,01395 | -0,00300 | -0,00580 | -0,00159 |
| Primero B | 30 | 2 | 2 | 6 | 39 | 19/0/20 | 25/0/14 | -0,01070 | -0,00610 | +0,00210 | -0,00323 |
| Paridad 0 | 29 | 3 | 1 | 7 | 38 | 19/0/19 | 30/0/8 | +0,00000 | -0,01265 | -0,01325 | -0,00670 |
| Paridad 1 | 30 | 0 | 2 | 8 | 39 | 21/0/18 | 18/0/21 | +0,01230 | +0,00220 | +0,00630 | +0,00116 |
| Cuarto 1 | 17 | 0 | 0 | 3 | 18 | 10/0/8 | 13/0/5 | +0,01570 | -0,00560 | -0,00580 | -0,00296 |
| Cuarto 2 | 20 | 0 | 0 | 0 | 20 | 11/0/9 | 10/0/10 | +0,00595 | +0,00055 | +0,00210 | +0,00029 |
| Cuarto 3 | 18 | 2 | 0 | 0 | 20 | 9/0/11 | 14/0/6 | -0,01730 | -0,01015 | -0,01325 | -0,00537 |
| Cuarto 4 | 4 | 1 | 3 | 12 | 19 | 10/0/9 | 11/0/8 | +0,01940 | -0,00150 | -0,00360 | -0,00079 |
| Detectado | 9 | 0 | 1 | 2 | 12 | 8/0/4 | 7/0/5 | +0,01610 | -0,00210 | +0,01875 | -0,00111 |
| Edad 1 | 5 | 1 | 0 | 2 | 8 | 6/0/2 | 6/0/2 | +0,05885 | -0,00505 | -0,00660 | -0,00267 |
| Edad 2 a 3 | 6 | 1 | 0 | 2 | 8 | 3/0/5 | 7/0/1 | -0,05150 | -0,01740 | -0,02075 | -0,00921 |
| Edad 4 a 7 | 12 | 0 | 2 | 4 | 17 | 9/0/8 | 8/0/9 | +0,00880 | +0,00050 | -0,00200 | +0,00026 |
| Edad 8 o más | 16 | 1 | 0 | 5 | 21 | 9/0/12 | 12/0/9 | -0,01070 | -0,00430 | -0,00180 | -0,00228 |
| Sin antecedente | 11 | 0 | 0 | 0 | 11 | 5/0/6 | 8/0/3 | -0,01180 | -0,00260 | +0,00340 | -0,00138 |
| Ajuste negativo | 48 | 3 | 3 | 15 | 66 | 35/0/31 | 40/0/26 | +0,00610 | -0,00480 | -0,00200 | -0,00254 |
| Ajuste nulo | 11 | 0 | 0 | 0 | 11 | 5/0/6 | 8/0/3 | -0,01180 | -0,00260 | +0,00340 | -0,00138 |

## Mitades a 48 posiciones de distancia

Se emparejan las posiciones i e i + 48 del calendario, con igual fase,
paridad y orden, separadas por 5,76 s. Los cambios de calidad son
medianas del valor posterior menos el anterior entre las asignaciones
de geometría igual. Las pérdidas incluyen la ausencia de asignación.

| Ruta | Conserva | Pierde | Recupera | Falla ambas | Mismo soporte | ΔT11 | ΔD0 | ΔD1 | ΔD11 | ΔL |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 22 | 15 | 3 | 0 | 37 | -0,03220 | +0,03030 | +0,02720 | +0,02090 | +0,03609 |
| B | 23 | 14 | 2 | 1 | 37 | -0,04520 | +0,03030 | +0,01520 | +0,01280 | +0,03360 |

## Las seis decisiones discordantes

| PH | Fase | Válida | ΔT11 | ΔD1 | ΔD11 | ΔL |
|---:|---:|---|---:|---:|---:|---:|
| 63 | 6 | A | -0,12560 | -0,01610 | -0,01730 | -0,00852 |
| 77 | 6 | A | +0,08470 | -0,01150 | -0,01230 | -0,00609 |
| 84 | 2 | B | +0,01940 | +0,06100 | +0,09120 | +0,03229 |
| 85 | 6 | B | +0,07750 | -0,00080 | -0,01210 | -0,00042 |
| 95 | 6 | B | -0,07560 | -0,03640 | -0,05170 | -0,01927 |
| 98 | 2 | A | +0,03330 | -0,02110 | -0,00550 | -0,01117 |

En las tres pérdidas de B disminuyó L. En PH84 el bloque se recuperó
a pesar de un incremento notable de L. En esta muestra, seleccionar
siempre la variante con la dispersión más baja solo habría acertado
en dos de las seis discordancias. Las mediciones se usan para
investigar la señal. La aceptación sigue exigiendo las comprobaciones
originales del mensaje.
