# TIDE · Pilotos, dispersión y posición de inicio

[Protocolo](TIDE_PROTOCOL.md) · [Verificación y controles](TIDE_INTEGRITY.md) · [Fase y continuidad](TIDE_PHASE.md) · [Desplazamiento](TIDE_PREFIX.md)

**Controles PASS 2/2. Serie principal FAIL 7/8.** Sol D confirmó
la integridad de los datos y el veto del segundo sondeo de B1.
La relación alternativa de 0,272498 debía ser inferior a 0,25.
Esa ambigüedad no identifica un interferente. B1 completó su
transporte y quedó reservado. No se puede decidir repetibilidad ni
magnitud oficial. Las cifras siguientes son descriptivas.

## Decisión sobre la misma captura física

Se mantuvo la ponderación W tras calibrar. A usa el prefijo detectado
o el inicio nominal. Si falta la detección, B suma al nominal el
último desplazamiento medido desde PH8. Hubo 560/640 comparaciones
y 112/128 identidades. Se recibieron y admitieron 1456/1664 Y1,
672/768 C1, 28/32 sondeos y 728/832 inspecciones de cada subtrama.
Las siete sesiones cubren 336/384 parejas y 112/128 celdas del diseño.
Las primeras ocho posiciones de cada sesión son de calibración.

| Sesión | A y B, solo A, solo B, ninguno | A / B de 80 | Sin asignación A / B | Agotó A / B | Cambios / medibles | Δ T11 | Δ L |
|---|---|---|---|---|---|---:|---:|
| A1 | 77/1/1/1 | 78/78 | 1/1 | 1/1 | 40/38 | +0,00245 | −0,02249 |
| A2 | 78/0/1/1 | 78/79 | 2/1 | 0/0 | 59/58 | +0,00710 | −0,01229 |
| A3 | 78/0/1/1 | 78/79 | 2/1 | 0/0 | 42/41 | +0,00890 | −0,00294 |
| A4 | 78/0/1/1 | 78/79 | 1/1 | 1/0 | 40/40 | +0,00290 | −0,01623 |
| B1 | veto | — | — | — | — | — | — |
| B2 | 72/1/5/2 | 73/77 | 7/3 | 0/0 | 65/57 | +0,00850 | −0,00837 |
| B3 | 57/1/20/2 | 58/77 | 1/3 | 21/0 | 52/50 | +0,10185 | −0,05733 |
| B4 | 78/0/1/1 | 78/79 | 2/1 | 0/0 | 30/29 | −0,01130 | −0,00151 |
| Total | 518/3/30/9 | 521/548 | 16/11 | 23/1 | 328/313 | +0,01520 | −0,01316 |

Del 93,04 % al 97,86 % de las ocasiones admitidas, diferencia de
4,82 puntos. Seis sesiones con saldo positivo y un empate. Ninguna
logró 80 de 80. Se encontraron asignaciones en 540/4/9/7, por el
mismo orden. Las 540 dobles coinciden en geometría. De los 30 rescates,
21 tienen dos asignaciones y nueve solo B. Las tres pérdidas son de
asignación. Entre los nueve fallos conjuntos, siete carecen de ambas
asignaciones, uno agotó solo A sin asignación B y uno agotó ambas.

De los 232 inicios sin cambio, 221 tenían detección actual, cinco
carecían de antecedente y seis usaron un antecedente cero. Se aceptaron
227/232 por ambas rutas. Fuera del contraste, en las 112 identidades
programadas hubo 106 aceptaciones, dos ausencias de asignación y cuatro
agotamientos de ambas rutas en B3, PH69, 81, 92 y 93. Incluidas estas
identidades hubo 627 y 654 aceptaciones sobre 672.

## Qué varió tras ecualizar

En los 313 cambios con asignaciones comparables se incluyen los fallos.
T mide coherencia de pilotos reservados y D la dispersión de magnitudes
de las componentes. L combina D0 y D1 ponderadas por el número de
componentes. D11 forma parte de D1. No conocemos los símbolos enviados
de manera independiente para calcular EVM. Las medianas siguientes
se calculan sobre diferencias B menos A de cada par.

| Subgrupo | n | Δ T01 | Δ T23 | Δ T11 | Δ D0 | Δ D1 | Δ D11 | Δ L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Todos | 313 | +0,00960 | +0,02050 | +0,01520 | −0,01460 | −0,01580 | −0,01450 | −0,01316 |
| Dos éxitos | 291 | +0,00760 | +0,01630 | +0,00850 | −0,01280 | −0,01300 | −0,01220 | −0,01095 |
| Agotamiento A, éxito B | 21 | +0,09730 | +0,29810 | +0,24780 | −0,11650 | −0,07820 | −0,07500 | −0,09655 |
| Dos agotamientos | 1 | −0,00650 | −0,04620 | −0,01080 | −0,00330 | +0,01320 | +0,01540 | +0,00544 |

T11 subió en 187/313 y L bajó en 229/313. Mejoraron ambas en 147
y empeoraron en 44. En las 21 recuperaciones medibles mejoraron ambas
en cada par. T11 mediano pasó de 0,32060 a 0,60560 y L de 0,45956 a
0,36146. **Veinte corresponden a B3 y una a A4.** Sin B3 quedarían
+8/480 y medianas +0,00430 y −0,00869 en 263 cambios medibles.
En B4 se ganó una asignación pese a que la mediana de ΔT11 fue negativa.

En A hubo tres sesiones con agotamientos y cuatro sin ellos, todas
con asignaciones. En las tres con ambos resultados, nueve estratos
y 156 cruces acierto frente a agotamiento dieron diferencias medias de
medianas de +0,14648 en T11 y −0,06108 en L. La fracción favorable
con medio crédito por empate fue de 0,73866 y 0,79327, respectivamente,
con igual peso entre sesiones y estratos comunes. En B solo hubo un
agotamiento en A1 y seis sesiones sin ellos. En nueve cruces de un
estrato la diferencia fue +0,04630 y +0,00619, fracciones 0,77778 y
0,33333. Ese último fallo no se explica solo por mayor dispersión.

## Distribución del saldo y límite

| Grupo | A / B | n | Saldo | Cambios medibles | Δ T11 | Δ L |
|---|---|---:|---:|---:|---:|---:|
| Bloque A | 312 / 315 | 320 | +3 | 177 | +0,00420 | −0,01241 |
| Bloque B | 209 / 233 | 240 | +24 | 136 | +0,02420 | −0,01467 |
| Modo 2 | 214 / 234 | 240 | +20 | 129 | +0,02410 | −0,02289 |
| Modo 3 | 307 / 314 | 320 | +7 | 184 | +0,00600 | −0,00853 |
| Orden 0 | 259 / 273 | 280 | +14 | 157 | +0,01180 | −0,01365 |
| Orden 1 | 262 / 275 | 280 | +13 | 156 | +0,01880 | −0,01181 |
| Paridad 0 | 261 / 272 | 280 | +11 | 155 | +0,01810 | −0,01245 |
| Paridad 1 | 260 / 276 | 280 | +16 | 158 | +0,00935 | −0,01338 |
| Fase 0 | 107 / 117 | 120 | +10 | 63 | +0,02910 | −0,01769 |
| Fase 2 | 154 / 156 | 160 | +2 | 98 | +0,00360 | −0,00746 |
| Fase 4 | 107 / 117 | 120 | +10 | 66 | +0,02395 | −0,03177 |
| Fase 6 | 153 / 158 | 160 | +5 | 86 | +0,00865 | −0,01071 |

Saldos bloque por modo +1, +2, +19 y +5. Por cuartos de 140
comparaciones son −1, +1, +15 y +12. En parejas de la misma fase
5,76 segundos después, A pasó de 275 a 246 éxitos y B de 275 a 273,
sobre 280. Se observaron 96 de 286 ocasiones en 11,4 s por sesión,
separadas por 120 ms. Hay 190 ocasiones sin observar por sesión.
La mejora descriptiva no satisface los criterios de repetibilidad
ni demuestra recepción sostenida a 40 ms.

## Discrepancia que queda por localizar

Las 560 comparaciones tienen máscara SF5 igual a 1 en ambas rutas,
incluso las 20 que carecen de asignación primaria en al menos una ruta.
La búsqueda independiente prueba tres hipótesis. La primaria elige
una mediante PCFICH y publica el CFI usado solo al obtener una
asignación. La máscara por sí sola no confirma el contenido del bloque.
Falta observar el CFI elegido al fallar y volver a comprobar todo el
trayecto sobre las mismas muestras sin cambiar los criterios de éxito.
