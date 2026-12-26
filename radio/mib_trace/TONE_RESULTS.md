# TONE · Validación de la combinación por tono en el ESP32-S3

[Protocolo previo y procedencia](TONE_PROTOCOL.md) · [Contraste anterior](BOUNDARY_RESULTS.md)

Astra propuso comprobar si el promedio del canal de dos tonos vecinos
explicaba parte de la dispersión. Sol revisó el alcance, los indicadores
y los criterios. Luna preparó dos rutas de ecualización con la misma
estimación de canal, el lector, las métricas y las pruebas de regresión.
El control A es el método temporal que antes se llamó B. El nuevo B
solo cambia la combinación y la normalización de los dos tonos.

## Comprobación local previa a la prueba física

Aplicación idéntica a la de BOUNDARY. La tabla usa 44 bytes por pareja
y necesita 40 bytes más por bloque de recursos. El mecanismo que toma
la decisión, la combinación temporal, la calibración, la referencia
de piloto y el formato de medida se conservan. Huellas SHA-256 de la
prueba, sin incorporar muestras o identificadores de la señal.

| Archivo | SHA-256 |
|---|---|
| TONE_PROTOCOL.md | `5780002CBED24818D07D2BBF66B285FF24B09DED7A6E2F1556BA5F11097A3F16` |
| app_main.c | `868E93109AD822378D360B14CC8D23552C4E5859CD7CC190175AD72C868B39F2` |
| dl_rar.c | `D5310A3890F2185DD0632FEC6BA7567CE9C5F8C7053711940FAB6A1431C89797` |
| tone.bin | `3E05188E57F813FA7FA5D56E561DFE1EEFD7649625719BB2433459304B14DCB6` |
| tone.elf | `A0220BB0FF1CAE28AB7772BC26469D8D7E1ADD1429D4C18D2387026230AC9DAE` |

En PC se extrajeron las funciones del receptor y se contrastaron con la
rama de cuatro puertos de srsRAN identificada en el protocolo, objeto
Git `bd6dabe15637c2eb51887b45c348a1f2fc8b0059`. Se adaptó la sintaxis de
los complejos para MSVC y se dividió la salida de referencia por raíz
de dos para igualar las escalas. Hubo 131.072 salidas en 32.768 grupos,
cero diferencias fuera de tolerancia de 2 × 10⁻⁶ y máximo 2,765 × 10⁻⁷
para el error absoluto dividido por el mayor entre uno y el módulo de la
referencia. Los cambios de signo y ganancia se detectaron en las 131.072
salidas de cada control negativo. Se comprobó también un caso adverso
de ganancia desigual que aumenta la interferencia entre símbolos.

En la regresión local hubo 252 configuraciones de calibración y 252 de
medida. Cada grupo cubrió 149.112 pares, 596.448 componentes por ruta,
106.056 pares de datos y 43.056 con señales de referencia. En la parte
de medida se comprobaron 28.152 iniciales, 41.472 después de s4 y
79.488 después de s8. A coincidió con la ruta anterior en los bits
de los flotantes de salida, ganancias, momentos, dispersión y valores
de decisión activos antes y después de cuantizarlos. Ambas salidas
de calibración conservaron sus resultados. El control independiente
por columnas de B también pasó. Se verificaron las 27 pruebas de los
lectores y el lector rechazó sesiones recicladas.

Las comprobaciones anteriores usan vectores matemáticos y compilación
local en PC. No forman parte de los resultados de recepción. Se verificó
que las huellas de las fuentes del banco y el firmware se mantuvieron
entre la prueba local definitiva y la adquisición. El archivo de vectores
tone_equivalence.inc de esa prueba tiene huella
`8B184DC4FD503779C0E59E3133E064A10F9FC3F02457EA86DD8CF8FFE03BE14B`.

## Verificación de la medición en la placa

Se programó solo la partición de aplicación y se verificó el contenido
de flash. Se completaron los dos reinicios de control con 44/44 TR1,
384/384 Y1, 192 inspecciones en cada subtrama, ocho sondeos y 190/190
intervalos de dos pasos en el límite. Se obtuvieron 39 y 44 referencias.
En las 72 directas, 2.407 discrepancias con la orientación prevista
frente a 18.558 en la invertida y 8.864 al girar. La reserva fue válida
en ambos arranques. Sol D verificó la habilitación por separado.
SHA-256 de tonecheck.json
`F5D38594BBDF380CB1246C5D2F5FE64323F76095CC6E83783B917044CB4B62E8`.

En las 169 asignaciones del control las diferencias medianas de D0,
D1 y D11 fueron +0,0007, +0,0006 y +0,0009. A consiguió 39 directas
y 44 parejas con alguna aceptación. B consiguió 33 directas y 43
parejas sobre 44. El criterio de habilitación comprobaba la integridad
del instrumento con independencia del signo de esas diferencias.
Las dos sesiones quedaron fuera de todas las tablas siguientes.

## Ocho reinicios físicos separados del control

**Selección FAIL.** La prueba independiente con la misma imagen se
realizó sin volver a escribir la aplicación y sin sustituir registros.
SHA-256 de tone.json
`5473BF760D00C7CD54FB01E9EA3EA76245BC6B75B85B5FB01F080A33429C6F07`.

Se recibieron 176 TR1 y 1.535 de 1.536 paquetes Y1. En el sexto reinicio
faltó la segunda copia del índice 25 y se contabilizó una línea dañada.
Se conserva la primera ronda íntegra y se excluye la sesión del análisis.
En el octavo, con los paquetes completos, el intervalo de entrada en
el índice 66 fue de seis pasos y 119,999525 ms. Hay dos oportunidades
de 40 ms intermedias sin medir. Se excluye también ese reinicio.
Se desconoce el origen físico o de transporte de ambos incidentes.

En las seis sesiones utilizables se verificaron 132 TR1, 1.152 Y1, 576
inspecciones por subtrama, 24 sondeos y 570 intervalos positivos de dos
pasos, entre 39,999716667 y 39,999983333 ms. De las 176 parejas previstas
por método, 132 admiten el contraste y 44 quedan sin validar. Seis
sesiones pasan sus controles de tiempo. El criterio conjunto requiere
las ocho. El registro contiene 256 referencias de signo verificadas,
216 directas con 6.586 signos discrepantes, 56.531 al invertir y 26.877
al girar, con 819 ceros aparte.

### Dispersión y decodificación

Cada ΔD es la mediana por asignación fiable del valor por tono menos
el valor del promedio. Cada ΔT compara el canal temporal compartido
frente al crudo. Una unidad de la tabla equivale a 0,0001. La última
fila muestra las medianas de diferencias individuales agrupadas y
los recuentos de las seis sesiones admitidas. Las dos últimas columnas
tienen 22 oportunidades por ruta y sesión.

| Sesión | Fiables | ΔD0 | ΔD1 | ΔD11 | ΔT01 | ΔT23 | ΔT11 | Directas A / B | Parejas válidas A / B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 86 | 1 | 8 | 8,5 | 1504,5 | 976,5 | 855 | 16 / 14 | 22 / 22 |
| 2 | 85 | 9 | 4 | 7 | 1294 | 672 | 552 | 20 / 18 | 22 / 21 |
| 3 | 86 | 8,5 | -2 | 1,5 | 1308,5 | 675 | 827,5 | 19 / 16 | 21 / 22 |
| 4 | 86 | 4 | 9 | 10 | 1391 | 551 | 244 | 19 / 15 | 22 / 22 |
| 5 | 84 | 6 | 7,5 | -2 | 1287 | 1025,5 | 535,5 | 19 / 18 | 21 / 22 |
| 6 | Y1 incompleto | — | — | — | — | — | — | — | — |
| 7 | 86 | 12,5 | 4,5 | 10 | 1338 | 714,5 | 783 | 21 / 21 | 22 / 22 |
| 8 | Salto de cuatro pasos extra | — | — | — | — | — | — | — | — |
| Seis verificadas | 513 | 7 | 5 | 6 | 1364 | 759 | 639 | 114 / 102 | 130 / 131 |

Las medianas de D0, D1 y D11 aumentaron 0,0007, 0,0005 y 0,0006. De
513 asignaciones, D0 bajó en 213 y subió en 293, D1 bajó en 218 y subió
en 286 y D11 bajó en 224 y subió en 282. Las demás empataron. El
canal temporal mejoró la predicción de T01, T23 y T11 respecto al
crudo en 484, 443 y 420 observaciones. **Ambas rutas recibieron esa
misma mejora del canal.** Ninguna sesión íntegra reunió las tres
reducciones de dispersión. Incluso si ambas excluidas cumplieran todos
los criterios de calidad, el máximo sería dos de las cinco necesarias.

A obtuvo 114 lecturas directas, 12 rescates por suma y 4 segundas
válidas por sí solas. B obtuvo 102, 28 y 1. En las parejas completas
hubo 130/132 frente a 131/132. B ganó en dos sesiones, empató en tres
y perdió en una. Aunque ambas sesiones descartadas hubieran favorecido
a B, solo alcanzaría cuatro de las cinco victorias necesarias.
La falta de control en dos reinicios impide estimar el efecto completo.
En los seis disponibles el aumento de rescates compensó la caída de
lecturas directas. Como solo se decodificó la ruta asignada en cada
oportunidad, la evidencia de decodificación es intercalada y la de
dispersión es emparejada sobre las mismas muestras.

### Pilotos y símbolos en aciertos y fallos

Las celdas son medianas agrupadas de las primeras lecturas fiables.
Los pilotos compartidos se miden en cada ocasión. A y B operan en
distintos instantes del calendario.

| Método y resultado | n | T11 | D11 | T23 | D1 | T01 | D0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Promedio, aciertos | 114 | 0,6287 | 0,3462 | 0,69165 | 0,3404 | 0,5148 | 0,3614 |
| Promedio, fallos | 14 | 0,5858 | 0,40545 | 0,6478 | 0,4415 | 0,4453 | 0,44615 |
| Por tono, aciertos | 102 | 0,6177 | 0,3381 | 0,71005 | 0,33365 | 0,55475 | 0,3642 |
| Por tono, fallos | 28 | 0,5985 | 0,38625 | 0,66935 | 0,3908 | 0,4553 | 0,44025 |

Al comparar las medianas dentro de cada sesión con aciertos y fallos
fiables, la dispersión fue mayor en los fallos en las tres zonas
simultáneamente en 5/5 sesiones comparables de A y 6/6 de B. S7 no tuvo
fallos fiables de A. T01, T23 y T11 fueron menores en los fallos en
3/5, 3/5 y 2/5 sesiones en A y 5/6, 4/6 y 4/6 en B. S6 y S8 eran ambas
del modo 3. Quedan cuatro sesiones de fase 0 y dos de fase 2, por lo
que no se puede inferir el efecto de cambiar de fase usando estas cifras.

En A hubo 256 cruces de acierto y fallo con la misma asignación,
sesión, fase y versión de redundancia. T11 señaló el acierto en 142 y
D11 en 243. En B, 245 y 359 sobre 445. El grupo de aciertos de la
variante tiene una D11 baja pero contiene menos observaciones.
Condicionar a haber acertado cambia la muestra. Por eso se valoró el
método midiendo también las dos dispersiones sobre la misma señal en
las 513 asignaciones.

### Discrepancias de signo

Se conserva la separación del control y los casos sin referencia.
Las sesiones 6 y 8 quedaron fuera de los dos métodos. Las diferencias
en puntos porcentuales son internas a cada ruta.

#### Control por promedio A

| Sesión | Fase | Directas | Rescatadas | Fiables sin referencia | Sin asignación | Error directo % | Error rescatado % | Δ en puntos | Controles |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 0 | 16 | 4 | 0 | 2 | 10,127 | 14,606 | 4,479 | OK |
| 2 | 2 | 20 | 2 | 0 | 0 | 12,050 | 17,096 | 5,046 | OK |
| 3 | 0 | 19 | 2 | 1 | 0 | 8,144 | 13,280 | 5,135 | OK |
| 4 | 2 | 19 | 3 | 0 | 0 | 10,953 | 15,241 | 4,288 | OK |
| 5 | 0 | 19 | 1 | 1 | 1 | 11,224 | 17,133 | 5,909 | OK |
| 7 | 0 | 21 | 0 | 0 | 1 | 10,372 | -- | -- | OK |

#### Combinación por tono B

| Sesión | Fase | Directas | Rescatadas | Fiables sin referencia | Sin asignación | Error directo % | Error rescatado % | Δ en puntos | Controles |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 0 | 14 | 8 | 0 | 0 | 10,223 | 15,968 | 5,745 | OK |
| 2 | 2 | 18 | 3 | 0 | 1 | 11,914 | 19,176 | 7,262 | OK |
| 3 | 0 | 16 | 6 | 0 | 0 | 8,545 | 12,793 | 4,248 | OK |
| 4 | 2 | 15 | 6 | 0 | 1 | 11,513 | 16,297 | 4,784 | OK |
| 5 | 0 | 18 | 4 | 0 | 0 | 10,368 | 15,886 | 5,518 | OK |
| 7 | 0 | 21 | 1 | 0 | 0 | 9,727 | 16,724 | 6,996 | OK |

En A la diferencia rescatadas menos directas fue de +4,971 puntos en
las cinco sesiones con ambas clases de referencia. En B fue de +5,759
puntos en las seis disponibles, positiva en las seis. El contraste
previsto para ocho quedó sin estimar. En B las tasas por lectura fueron
10,37 % con resolución directa y 15,72 % cuando se necesitó rescate.
El decodificador usa la señal medida para obtener el mensaje, así que
este control carece de referencia de bits independiente.

## Dictamen de Sol D

**FAIL para seleccionar el combinador por tono.** D verificó la reserva,
las pruebas locales, el origen de las ecuaciones, el calendario y los
controles de las dos sesiones iniciales. Recalculó las coberturas,
los vetos y los efectos de las ocho sesiones. A partir de la primera
ronda de cada reinicio se observan 759 de 760 intervalos dentro del
límite. No se reconstruyó la segunda ronda para aceptar S6. La
orientación de las lecturas verificadas fue correcta. Fallaron el
conjunto de integridad, los criterios de calidad y de parejas, el
contraste completo de signos y la exigencia de tiempo. Se conserva el
promedio como referencia. La variante queda fuera de HOLD.

La placa se usó en recepción pasiva de difusión pública. Las consultas
de Monogoto de las dos ventanas no mostraron eventos ni sesión de datos.
La imagen del GPS y los dos archivos de recuperación conservaron sus
huellas y MicroCore quedó intacto.

## Reproducción sin abrir un puerto

En la carpeta de los ensayos se puede repetir el análisis local.
Los dos primeros programas usan el entorno de Visual Studio C++ y las
fuentes archivadas. El primero consulta además el repositorio Git de
srsRAN de microcore_rx/.temp. Las comprobaciones de registros requieren
el intérprete de Python que incluye pyserial.

~~~powershell
python -B tone_reference.py $Stage
python -B tone_equivalence.py $Stage
python -B tone_metrics.py --self-test
python -B tone_metrics.py tonecheck.json
python -B tone_metrics.py tone.json
~~~

La última orden debe dar código 2 para dejar constancia de la selección
fallida. Se conservaron todos los intentos y no se reunieron los datos
del control con los de la serie.
