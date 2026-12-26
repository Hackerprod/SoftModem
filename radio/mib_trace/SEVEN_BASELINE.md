# SEVEN · Qué queda por resolver con el mismo inicio

[Resultados de PRISM](PRISM_RESULTS.md) · [Comprobación de los diagnósticos previos](PRISM_INTEGRITY.md) · [Plan del contraste](SEVEN_PROTOCOL.md)

Este análisis es anterior al ensayo nuevo. Las series reales TIDE,
BUOY y PRISM se midieron por separado. En ellas el inicio nominal A y
el inicio B, que retiene el desplazamiento anterior en un hueco del
prefijo, se aplicaron sobre la misma captura. Los registros fallidos
se excluyen por los dictámenes originales y se mantienen en el
inventario. No se usan los controles técnicos ni las identidades para
los contrastes. La diferencia entre las series no se atribuye a un
cambio de código ni de condiciones ambientales.

## ¿Basta con cambiar de inicio?

De 24 reinicios se admitieron 16, con 1280 de 1920 comparaciones.
La columna 11 corresponde a dos aceptaciones, 10 a solo la de A,
01 a solo la de B y 00 a dos fallos. Agotamientos con asignación
se separan de la ausencia de asignación.

| Serie | Admisión | n | 11 | 10 | 01 | 00 | Agota B | Falta asignación B | Agotan ambos |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TIDE | 7/8 | 560 | 518 | 3 | 30 | 9 | 1 | 11 | 1 |
| BUOY | 5/8 | 400 | 334 | 4 | 48 | 14 | 4 | 14 | 4 |
| PRISM | 4/8 | 320 | 228 | 7 | 52 | 33 | 34 | 6 | 29 |
| Total | 16/24 | 1280 | 1080 | 14 | 130 | 56 | 39 | 31 | 34 |

Con asignación común y cambio de inicio hay 113 resultados
discordantes. B acertó 108. Elegir el inicio de mayor T11 habría
acertado 102 y el de menor L, 104. Los dos indicadores favorecieron
al vencedor en 95, eligieron al perdedor en dos y discreparon en 16.
No hubo empates en T11 o L en estas 113 discordancias. No se
aprueba una selección retrospectiva con ninguna de estas reglas.

| Serie | Discordancias | B válido | T01 | T23 | T11 | D0 | D1 | D11 | L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| TIDE | 21 | 21 | 18 | 21 | 21 | 20 | 20 | 20 | 21 |
| BUOY | 39 | 39 | 37 | 35 | 38 | 37 | 37 | 37 | 38 |
| PRISM | 53 | 48 | 35 | 47 | 43 | 37 | 46 | 43 | 45 |
| Total | 113 | 108 | 90 | 103 | 102 | 94 | 103 | 100 | 104 |

Las siete últimas columnas cuentan cuántas veces el sentido de
la medida favorece a la ruta válida. Los casos de B válido predominan
y los 16 reinicios comparten un solo receptor.

## Cuando las dos rutas agotan las iteraciones

Todos los agotamientos de B tenían asignación también en A. Cinco
de los 39 tenían solución en el otro inicio. De los 34 restantes,
25 ocurrieron sin detección del prefijo y con cambio de inicio, nueve
con detección y el mismo inicio. Se observaron diez en fase 0, seis
en fase 2, cinco en fase 4 y trece en fase 6. De los otros 22 casos
00, en 20 faltó la asignación en ambos y en dos solo apareció en A,
sin que A pudiese terminar de leer el mensaje.

Para cada uno de los 34 se buscó la mediana de las aceptaciones B
del mismo reinicio, fase, RV, geometría, orden, paridad y detección
del prefijo, con asignación común. Los 34 tuvieron contraparte.
Hubo 109 aciertos distintos en 135 usos. La unidad de las siguientes
medianas es el fallo, con posibles aciertos compartidos entre filas.

| Indicador | Favorece el acierto | Empates | Mediana de aciertos menos fallo |
|---|---:|---:|---:|
| T01 | 24/34 | 0 | +0,04570 |
| T23 | 21/34 | 0 | +0,06250 |
| T11 | 27/34 | 0 | +0,10220 |
| D0 | 28/34 | 1 | −0,03705 |
| D1 | 26/34 | 0 | −0,03343 |
| D11 | 26/34 | 0 | −0,04135 |
| L | 29/34 | 0 | −0,03988 |

Astra y el análisis independiente coincidieron. La distorsión inicial
D0 ya presenta diferencias y 29 de los 34 casos se concentran en
PRISM. No hay evidencia para atribuir todas las pérdidas a la parte
final. El ensayo nuevo aísla si refrescar el canal de datos en s7
predice mejor la referencia reservada de s11 y recupera bloques.
Incluso si hubiera resuelto los 39 agotamientos de B sin regresión
en este histórico, la ventaja habría sido 39/1280, unos 3,05 puntos
porcentuales. No es un límite de una serie nueva ni una razón para
rebajar el requisito de magnitud.
