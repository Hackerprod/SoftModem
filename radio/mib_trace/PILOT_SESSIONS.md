# Pilotos y dispersión en sesiones con y sin pérdidas

## Pregunta

¿La calidad del canal también distingue reinicios que recuperan todas
las parejas programadas de aquellos que pierden alguna? El contraste se
refiere a la lectura estricta de información pública SIB1 desde la placa
física. No mide conectividad de datos. Una pareja se recupera cuando
alguna de las dos oportunidades supera todos los controles. Se cuentan
los fallos sin asignación, aunque no tengan disponible una medida de
calidad. Una sesión sin pérdidas recupera las 22 parejas previstas con
el método temporal. Esto no exige que cada oportunidad individual tenga
éxito.

## Conjuntos y comparabilidad

Análisis descriptivo de [SCRATCH](SCRATCH_RESULTS.md),
[BALANCE](BALANCE_RESULTS.md), [BOUNDARY](BOUNDARY_RESULTS.md) y
[TONE](TONE_RESULTS.md). Se incluyen las sesiones con barridos y
controles verificables según sus respectivos informes, sin controles
previos. Se usa únicamente el canal temporal con promedio de dos tonos,
con las mismas actualizaciones s4 y s8 en todas las series. Es B en
las tres primeras y A en TONE. Los cuatro protocolos incluyen la misma
calibración y alternancia en parejas. Otros elementos, como la ruta
intercalada, el coste de la instrumentación y el momento del ensayo,
varían entre series. Se conservan las exclusiones originales.

| Serie | Sin pérdidas | Con pérdidas | Excluidas | Primeras fiables |
|---|---:|---:|---|---:|
| SCRATCH | 5 | 2 | S6 | 152 |
| BALANCE | 1 | 6 | S8 | 141 |
| BOUNDARY | 3 | 5 | Ninguna | 163 |
| TONE | 4 | 2 | S6, S8 | 128 |
| Total | 13 | 15 | 4 de 32 | 584 |

Se toman las primeras lecturas con asignación de confianza, índices
8, 10, …, 94 de cada registro. Para cada reinicio se calcula la mediana
de cada medición sobre esas lecturas. Después se toma la mediana de los
reinicios con igual peso dentro de cada grupo. No se asigna calidad a
los 32 casos sin asignación fiable. Todas las primeras fiables dentro
de cada combinación de ensayo y fase tienen la misma geometría de
asignación. La fase 0 coincide con RV0 y la 2 con RV2.

## Comparación descriptiva

| Indicador | 13 sin pérdidas | 15 con pérdidas | Cruces a favor de la sesión sin pérdidas |
|---|---:|---:|---:|
| Coherencia inicial T01 | 0,5014 | 0,4521 | 13 de 18 |
| Coherencia T23 | 0,6568 | 0,6215 | 11 de 18 |
| Coherencia final T11 | 0,57415 | 0,4914 | 14 de 18 |
| Dispersión inicial D0 | 0,3791 | 0,3992 | 13 de 18 |
| Dispersión de la segunda mitad D1 | 0,35555 | 0,3834 | 16 de 18 |
| Dispersión final D11 | 0,35655 | 0,3864 | 16 de 18 |
| Giro absoluto de los pilotos en radianes | 0,219 | 0,344 | 13 de 18 |
| Porcentaje de componentes cuantizadas a cero | 3,585 % | 3,799 % | 13 de 18 |
| Primeras con asignación fiable de 22 | 22 | 21 | 14 de 18 |
| Primeras con aceptación directa de 22 | 19 | 10 | 15,5 de 18 |
| Parejas con alguna aceptación de 22 | 22 | 20 | Por definición |

Los cruces comparan todos los pares de sesiones de distinto desenlace
dentro de la misma serie y fase. T mayor, D menor, giro menor y menos
ceros favorecen a la sesión sin pérdidas. Se da medio punto al empate.
Hay seis estratos mixtos. SCRATCH aporta 3 y 2 cruces, BALANCE 0 y 2,
BOUNDARY 4 y 3 y TONE 4 y 0, por fase 0 y 2 respectivamente. Los
18 cruces reutilizan sesiones. No son 18 pruebas independientes ni una
estimación de precisión en uso futuro. T23 y T11 son predicciones de
pilotos reservados. La dispersión ignora el signo de las componentes y
su descenso no implica por sí solo una reducción del error de bits.

Para reproducir las series, usar `join.trust` para la primera,
`join.accepted` en cualquiera de las dos posiciones para la pareja y
`span.b` para el método. Medir T01 con `smt.t01`, T23 y T11 con
`span.t23b` y `span.t11b`. Para D0 y D1 usar SMT salvo en TONE, donde
ambas proceden de QUAL. Tomar D11 de `span.d11b` salvo en TONE donde
se toma de `span.d11a`. Dividir esas seis métricas por 10.000. Para el
giro usar el valor absoluto de `qual.angle` dividido por 1.000. Para
los ceros usar `smt.zero` dividido por la suma de `qual.n0` y `qual.n1`.

Se deja la serie CONFIRM fuera de este análisis histórico. La repetición
del contraste con sus datos se informará por separado sin cambiar la
selección ni las exclusiones.
