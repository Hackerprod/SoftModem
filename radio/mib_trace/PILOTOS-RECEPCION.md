# SKYNET SoftModem · Pilotos, ecualización y recepción de SIB1

Se investigó qué distingue los mensajes públicos que el ESP32-S3 consigue
leer de los que se pierden. El receptor mide en la propia placa. Los
registros conservan contadores y medidas agregadas. La evidencia de las
tablas procede de capturas reales. La comprobación interna que ejecuta el
firmware al arrancar queda fuera de los recuentos.

## Qué explica mejor las diferencias observadas

En dos series de ocho reinicios hubo trece con alguna lectura de SIB1 y
tres sin ella. La mediana del giro absoluto de los pilotos fue **0,706
radianes con lecturas y 1,690 sin ellas**. La dispersión inicial de las
componentes QPSK resultó más parecida, 0,4041 y 0,4095. Estas cifras son
medianas de sesión, con el mismo peso para cada reinicio.

Dentro de cada reinicio, comparando la primera lectura a igualdad de
asignación y fase, la dispersión inicial separó mejor aciertos de fallos
en los ocho reinicios con ambos resultados. Ocho más carecieron de ese
contraste. Al corregir el giro y ampliar el análisis, las primeras
lecturas válidas tendieron a presentar menor dispersión inicial y mayor
coherencia entre pilotos de los puertos 2 y 3. La medida de dispersión
ignora el signo de las componentes. No permite afirmar que se conoce
el error de cada símbolo respecto a los datos originales.

- [Medición inicial y resultados por sesión](QUALITY_RESULTS.md)
- [Análisis retrospectivo de 40 reinicios con seguimiento](PILOT_FOLLOWUP.md)
- [Resultados anteriores sobre fases de captura](FASE-RECEPCION.md)

## Qué cambios funcionaron en la placa

Una pareja tiene dos oportunidades. Se cuenta una vez cuando al menos
una de ellas entrega SIB1 con todos los controles, incluido CRC y
análisis de estructura. En las pruebas de continuidad se exige cubrir
cada bloque de ocho y limitar la racha de fallos, incluidos los extremos.

| Ensayo | Observación | Decisión |
|---|---|---|
| [Corrección del giro](ANCHOR_RESULTS.md) | 69 frente a 165 parejas válidas de 176 por grupo | Superó la selección |
| [Continuidad de la corrección fija](HOLD_RESULTS.md) | 118 mensajes de 384 y 40 bloques de 48 cubiertos | Solo un reinicio de cuatro cumplió todo |
| [Seguimiento móvil](FOLLOW_RESULTS.md) | En la repetición completa, 129 frente a 141 parejas de 176. En seguimiento continuo, 46 bloques de 48 | No alcanzó la ventaja prevista. Dos reinicios de cuatro cumplieron continuidad |
| [Ponderación por potencia](POWER_RESULTS.md) | 89 frente a 106 parejas de 176. Dos reinicios sin medición de SIB1 | Cuatro victorias de ocho. No se seleccionó |

Los ensayos cruzados se comparan dentro de su propia serie. Las condiciones
de radio varían con el tiempo. Ni el número de mensajes aislado ni la
comparación del mejor reinicio entre series demuestran estabilidad.

## Efecto de filtrar los pilotos en las mismas muestras

El [primer cruce de suavizado](SMOOTH_RESULTS.md) comparó en cada
asignación los mismos símbolos antes y después de sustituir cada piloto
interior por una media local. Los pilotos de referencia posteriores
permanecieron fuera de ese filtro. De las 166 asignaciones observadas
tras calibrar, 117 mejoraron a la vez la dispersión de ambas mitades y la
coherencia con esa referencia. Las dos sesiones observables aportaron
43 frente a 36 parejas válidas de 44 por brazo. Al mantener los seis
arranques fallidos, la cifra fue de 43 frente a 36 sobre 176 previstas.
La evidencia inicial no bastó para seleccionar el cambio.

### Pérdidas anteriores a la ecualización

Se contrastaron los registros históricos desde QUALITY hasta SMOOTH.
Se infirió la paridad de los dos sondeos físicos a 40 MS/s a partir de
sus edades, comprobando el margen de redondeo. El cálculo es reproducible
con `python -B probe_retrospective.py`. De 64 arranques se conservaron
63 con ambos sondeos y registro completo. Un registro FOLLOW incompleto
quedó sin clasificar.

| Proyecciones | Ningún acierto | Uno | Dos | Arranques |
|---|---:|---:|---:|---:|
| SF0 y SF0 |0|0|8|8|
| SF0 y SF5 |0|2|8|10|
| SF5 y SF0 |0|7|9|16|
| SF5 y SF5 |8|9|12|29|

En los sondeos mixtos el registro histórico no indica cuál de los dos
acertó cuando solo hubo un acierto. No se debe inferir que SF5 siempre
falla ni que el origen físico de las pérdidas sea conocido.

### Contraste físico de SF0 y SF5 dentro del mismo inicio

[PROBE](PROBE_RESULTS.md) programó una comprobación en cada mitad, con
orden equilibrado y la misma exigencia de señal. **La referencia secundaria
fuerte validó SF0 en ocho de ocho reinicios y SF5 en ninguno.** Los picos
primarios superaron el umbral en ocho y dos. Los ocho arranques avanzaron
al barrido. Se siguió leyendo SIB1 en SF5.

En 684 asignaciones tras la calibración, el filtro mejoró la mediana de
los tres indicadores en los ocho reinicios. Las parejas con lectura
subieron de 127/176 a 162/176. En un intervalo se saltó de 40 a 120 ms.
Los otros 759 respetaron la cadencia. El requisito completo seguía pendiente.

## Concordancia de la señal después de ecualizar

[REPLICA](REPLICA_RESULTS.md) comprobó las observaciones que aparecen
dos veces en una misma asignación de difusión. Antes de cuantizar y de
combinar mensajes, un par cuyos signos coinciden aporta evidencia
distinta de la dispersión, que ignora el signo. En las primeras lecturas
de la rama filtrada se observó lo siguiente.

| Resultado | Lecturas | D0 | D1 | Coherencia temporal | Contradicciones de signo |
|---|---:|---:|---:|---:|---:|
| SIB1 válido |101|0,3562|0,3594|0,4824|29,85 %|
| Lectura fallida |61|0,4045|0,4017|0,4095|38,33 %|

Una correlación mayor entre repeticiones coincidió con el mensaje válido
en 1.065 de 1.108 comparaciones dentro del mismo reinicio, rama, geometría
y fase. No se deduce de ello cuál signo era correcto ni una tasa de error
real de los datos. Se detectaron 22 retrasos de la cadencia durante esta
medición, que se conserva como diagnóstico separado.

## Relación entre los pilotos y la distorsión en una serie completa

[REUSE](REUSE_RESULTS.md) conservó los 760 intervalos nominales. Sobre
677 asignaciones se volvieron a medir los símbolos con y sin filtrado
de los pilotos. Las medianas de las diferencias fueron −0,0269 en D0,
−0,0273 en D1 y +0,0822 en T01. Hubo mejora de las tres medianas en
8/8 reinicios. El filtrado permitió 159 frente a 133 parejas válidas
de 176 por rama. Un control negativo secundario de la segunda sesión
superó su límite. La variante quedó en investigación.

En la rama filtrada, las primeras lecturas válidas y fallidas volvieron
a separarse por la coherencia T01 de los pilotos, 0,5335 frente a
0,3767, y la dispersión de la segunda mitad, 0,3605 frente a 0,4205.
Las 97 válidas y 71 fallidas tenían asignación. Los ocho casos sin
asignación siguen contando al evaluar la tasa de éxito.


### Cómo comprobar los archivos

El inventario de evidencias (`PILOTS.sha256`, archivo local) vincula protocolos,
herramientas, informes, registros e imágenes de estas series. Para
comprobar localmente las huellas y la imagen que corresponde a cada
registro, desde esta carpeta se puede usar el verificador en Python.
Si se conserva la carpeta de compilación se pueden regenerar las dos
fuentes C en un directorio temporal y cotejar cada ELF con su imagen.

~~~powershell
python -B pilot_archive.py
python -B pilot_archive.py $Stage
python -B quality_sessions.py quality.json quality_check.json
python -B quality_contrasts.py sfprobe.json replica.json reuse.json
~~~

La comprobación del archivo conserva las sesiones con telemetría
incompleta. La integridad del archivo, el éxito del receptor y la
selección experimental de un cambio son comprobaciones distintas.
El [origen del receptor y sus licencias](README.md) se mantiene. Los
generadores de esta serie modifican la copia temporal de DUAL. El
receptor conserva el núcleo de NoModem y las dependencias declaradas
en el proyecto. Las medidas de dispersión, las comparaciones de pilotos
y las decisiones de ensayo se definen en los protocolos enlazados aquí.


## Actualizar el canal durante el mensaje

En [LATE](LATE_RESULTS.md), el receptor calculó dos estimaciones sobre
686 asignaciones usando 6.860 pilotos reservados de los puertos 2 y 3.
La coherencia de los puertos 0 y 1 y la distorsión final mejoraron en
8/8 sesiones. Los cuatro indicadores mejoraron a la vez en 4/8. Se pasó
de 264 a 307 lecturas válidas por 352 oportunidades y de 169 a 175
parejas por 176. Hubo un salto de captura y la selección no pasó.


## Separar los dos grupos de pilotos

En [PORTS](PORTS_RESULTS.md) se pudo contrastar el efecto de cuatro
variantes en siete reinicios de ocho. Renovar los puertos 0 y 1 obtuvo
44 primeras lecturas de 77, frente a 29 al conservar ambos grupos,
34 al renovar solo 2 y 3, y 39 al renovar los dos grupos. La mayor
reducción de dispersión final se observó al renovar ambos grupos.
La quinta sesión quedó sin información de aplicación de las variantes
y se perdieron turnos de captura. El ensayo no nominó ningún candidato.


## Dónde se interrumpe la lectura

Los siguientes recuentos cruzan las banderas de asignación, CRC,
estructura UPER y aceptación estricta. Incluyen calibración, sumas y
todos los turnos de cada sesión íntegra. Son una descripción de las
etapas. Los distintos tratamientos y sus condiciones de radio no son
intercambiables.

| Serie | Turnos | Sin asignación | Asignación sin CRC válido | CRC válido y estructura rechazada | SIB1 aceptado |
|---|---:|---:|---:|---:|---:|
| REUSE |768|31|316|0|421|
| LATE |768|21|155|0|592|
| PORTS, siete completos |672|41|251|0|380|
| Total |2.208|93|722|0|1.393|

La mayoría de las pérdidas observadas se produce después de obtener
una asignación y antes de poder confirmar el bloque. La tabla no separa
errores en la estimación de canal, interferencia, distorsión de los
símbolos ni errores del decodificador.


Se reproduce con [pilot_losses.py](pilot_losses.py) desde la misma
carpeta. El programa coteja la imagen con el registro, ejecuta los
validadores de cada serie y declara qué sesiones se excluyen por
estar incompletas. Los recuentos por etapa no alteran los dictámenes
de cada ensayo.


## Qué ocurre cuando los símbolos se repiten

En [SIGN](SIGN_RESULTS.md) se renovaron los pilotos de los puertos 2 y 3
en el símbolo 8. La dispersión tardía y las contradicciones entre copias
bajaron en las ocho sesiones. La proporción de desacuerdos pasó del
32,30 % al 31,18 % sobre 447.970 posiciones comparables. La primera
lectura válida pasó de 98 a 122 sobre 176. La medida de coherencia T23
mejoró en seis sesiones. En la ruta renovada, los desacuerdos separaron
aciertos y fallos mejor que T23 en condiciones comparables. Sol confirmó
las cifras. Diecinueve saltos y un control secundario ambiguo impidieron
confirmar el ensayo completo. Se conserva el resultado descriptivo.


## Medición de los tres últimos símbolos

[EPOCH](EPOCH_RESULTS.md) probó la estimación temporal completa frente
a la original. Las primeras lecturas pasaron de 28 a 108 sobre 176 y las
parejas de 131 a 167 sobre 176. Sobre 676 asignaciones se pudo aislar
el último ajuste. En solo dos de ocho reinicios mejoró a la vez la
predicción de los pilotos reservados y la dispersión de los tres últimos
símbolos. Se perdieron 12 intervalos. Los controles y la telemetría
pasaron, el candidato completo quedó sin seleccionar.


## Predicción sin ajuste en el símbolo 11

[SPAN](SPAN_RESULTS.md) reservó todos los pilotos del símbolo 11 y
obtuvo mejores valores de T11 y D11 en 119 de 166 asignaciones. La
prueba para reutilizar las transformadas entre las dos hipótesis de
control quedó bloqueada antes de poder compararlas. El decodificador
puede operar sin el bloque dedicado que esperaba esa prueba. El
[plan de reserva](RESERVE_PROTOCOL.md) separa el siguiente ensayo.

## Pilotos finales y dispersión por sesión

[SCRATCH](SCRATCH_RESULTS.md) resolvió el acceso a las tres rejillas
y verificó 345.600 tonos idénticos en la placa. En las siete sesiones
con controles completos, el método temporal subió de 104 a 150 parejas
válidas sobre 154. D1 ordenó aciertos y fallos en 518 de 633 contrastes
comparables, T23 en 349. En el sexto de los ocho intentos faltó parte
del informe de control. Se mantiene el fallo y la continuidad sin probar.

## Contraste por reinicio

[BALANCE](BALANCE_RESULTS.md) comparó las predicciones dando el mismo
peso a cada reinicio. En B la dispersión de la segunda mitad distinguió
mejor los aciertos que los pilotos de los puertos 2 y 3 en las siete
sesiones disponibles. En la zona final la dispersión ganó en cinco de
siete. Una ronda de la octava perdió dos copias de control, por lo que
la integridad de la serie falló. La media de ocho queda sin estimar.

## Discrepancias de signo

[TRUTH](TRUTH_RESULTS.md) verificó la posición de las componentes
sistemáticas y el distinto reparto según la fase. No se conservaron
mediciones de radio utilizables en los ocho intentos por un error
interno de cierre que requiere diagnóstico separado.


## Aciertos, fallos y signos de la lectura inicial

[BOUNDARY](BOUNDARY_RESULTS.md) obtuvo mediciones válidas en 8/8
reinicios. El método temporal presentó 97 primeras lecturas directas,
48 rescatadas, 18 con asignación sin referencia y 13 sin asignación
de confianza. En cada sesión hubo más discrepancias de signo entre
las rescatadas, +5,307 puntos de media. En 608 cruces comparables
la dispersión final distinguió 474 aciertos y la coherencia de los
pilotos finales 321. La dispersión de la segunda mitad distinguió
510 y sus pilotos 396. Entre rescatadas, los pilotos de los puertos
2 y 3 fueron más informativos al comparar tasas de error. No se
estimó una BER independiente ni se probó continuidad prolongada.


## Combinación por tono frente al promedio de dos tonos

En [TONE](TONE_RESULTS.md) ambos métodos usaron el mismo canal temporal.
Seis reinicios verificables, uno con una copia dañada y otro con un
salto de tiempo. En 513 asignaciones fiables, el cambio por tono aumentó
la mediana de las tres dispersiones. Hubo 114 directas con el promedio
y 102 con el cambio. Con una segunda oportunidad se llegó a 130 y 131
parejas sobre 132 respectivamente. Ni siquiera el mejor resultado
posible de las dos sesiones excluidas hubiera alcanzado el número de
victorias exigido. Se descartó el cambio. Sol D confirmó el resultado.


## Comparación de las sesiones con el mismo método

En [28 reinicios verificables de cuatro series](PILOT_SESSIONS.md)
la estimación temporal con promedios recuperó todas sus 22 parejas en
13 y perdió alguna en 15. Las medianas de D11 de ambos conjuntos fueron
0,35655 y 0,3864 respectivamente y las de T11 0,57415 y 0,4914.
D1 y D11 favorecieron a la sesión sin pérdidas en 16 de 18 cruces de
la misma fase y serie. T23 lo hizo en 11 y T11 en 14. Sol verificó los
conjuntos, exclusiones, ponderaciones y cifras. Estas 584 lecturas
iniciales fiables pertenecen a ensayos anteriores, no a otra adquisición.


## Confirmación del estimador temporal

En el [ensayo independiente CONFIRM](CONFIRM_RESULTS.md) se admitieron
los ocho reinicios. Las seis medianas mejoraron simultáneamente en los
ocho. El temporal ganó 40 parejas sobre 176 y los aciertos al primer
intento subieron de 44 a 117. Las 20 pérdidas que quedaron se
repartieron entre nueve sumas fallidas y once parejas a las que
faltó alguna asignación. Se verificaron las dos rondas de cada informe
y los 760 intervalos. En siete cruces de sesiones de la misma fase, D0,
D1 y D11 favorecieron a las sesiones sin pérdidas en los siete. Sol D
confirmó la selección para medir continuidad en un conjunto nuevo.


## Pilotos y dispersión en tramos consecutivos

En [CONFIRMHOLD](CONFIRMHOLD_RESULTS.md) se aceptaron 189 de 192
parejas en cuatro tramos físicos de 3,8 s. Las 159 primeras fiables
que pasaron tuvieron mediana de D11 de 0,3410 frente a 0,4150 en
las 29 que fallaron. T11 favoreció al fallo en una de las cuatro
sesiones. Hubo una suma fallida tras una primera muy dispersa y
una segunda considerablemente más limpia. La continuidad pasó en
4/4 y la cadencia en 379/380. Sol D confirmó el resultado conjunto
negativo. Se conserva el límite de 40 ms sin habilitar ENDURANCE.

## Comparación de la segunda lectura sola y combinada

El [control de SOLO](SOLO_RESULTS.md) falló en 43/43 comparaciones
solicitadas por un error del observador. Sin serie principal. En la
primaria del segundo reinicio D11 fue 0,3368 en 43 aciertos y 0,4119
en cinco fallos. T11 favoreció a los fallos. El [análisis histórico](SOLO_HISTORY.md)
encontró 104/127 transiciones donde la dispersión D1 favoreció al acierto,
frente a 69/127 para la coherencia final T11. El diagnóstico requiere
comprobar la reserva real de memoria temporal del segundo pase.

## Qué separa mejor los aciertos de los fallos

[El análisis de pilotos y símbolos](PILOT_CHANGES.md) distingue
las lecturas de un mismo reinicio de los cruces de sesiones enteras.
En los 34 reinicios con ambos resultados la dispersión final D11
mediana fue menor en los aciertos. La coherencia T11 fue mayor en 25.
Entre sesiones de la misma fase y serie, D11 favoreció a la sesión
sin pérdidas en 23 de 25 cruces intercalados, T11 en 19. Se documentó
también la [relación entre paridad y fase](PILOT_PARITY.md).

El [control de SOLOARENA](SOLOARENA_RESULTS.md) confirmó 34 usos de
memoria temporal y 21/21 identidades. Entre las 13 sumas de un único
reinicio hubo cinco ayudas y ningún perjuicio observado. Las dos
sesiones cubrieron 95/96 parejas, con 182/190 intervalos en plazo.
Los ocho retrasos ocurrieron después de una segunda decodificación.
Se conserva el resultado técnico negativo y no se abren las series.

## Dirección de los pilotos y fallos consecutivos

[ANGLE](ANGLE_RESULTS.md) encontró 327 parejas válidas, nueve
fallidas y 48 con veto entre las 384 previstas. Los 665 intervalos
admitidos cumplieron la cadencia. A3 perdió 11 posiciones consecutivas.
En esa racha empeoraron la proyección real de los pilotos y la dispersión,
aunque la magnitud de la correlación final creció respecto al tramo
anterior. La fracción del desajuste final de pilotos que admitiría
un giro ideal fue 6,21 % en primeras aceptadas y 11,75 % en las
fallidas. Aplicar el ángulo de s7 a s11 en los cálculos de referencia
empeoró 183 de 331 proyecciones. Se mantiene el canal aplicado.
Repetibilidad sin determinar y recepción sostenida fallida.
[Control de estratificación](ANGLE_HISTORY.md) y reproducción por Sol D.

## Ganancia y distorsión dentro de la misma lectura

[GAIN](GAIN_RESULTS.md) comparó los recortes y los ceros con dos pesos
sobre las mismas componentes en 190 asignaciones físicas. La dispersión
final se concentró más en los pares de menor potencia estimada en las
190. Los recortes disminuyeron de 189 a 2, los ceros aumentaron de
10.501 a 15.964. En primeras lecturas, W obtuvo 45 y U 42 sobre 48
cada uno en el control. En las cinco discrepancias locales a favor
de W la dispersión combinada ya era menor en la entrada que recibió W.
Un intervalo de 120 ms dejó la cobertura en 96/97 períodos de tiempo.
Integridad PASS, calendario FAIL y serie principal sin abrir.
[Comparación por mitades](GAIN_HALVES.md) y
[relación con el ajuste temporal](GAIN_PREFIX.md).

## Contraste sobre los mismos símbolos

[TWIN](TWIN_RESULTS.md) realizó dos decisiones sobre cada observación,
con controles de identidad. En el único reinicio íntegro W recuperó
25 de 29 fallos y conservó los 50 aciertos de U. Las recuperadas tenían
mayor dispersión que las aceptadas por ambos. Diez mejoraron sin recorte
en U. En el reinicio excluido tres posiciones requerían una o dos
muestras de entrada más para completar el último símbolo. Control FAIL
1/2 y contraste principal sin abrir. Ambas sesiones midieron a 120 ms.
[Calidad por fase](TWIN_PHASE.md) y [sesiones y cambios en el tiempo](TWIN_SESSIONS.md).


## Ventana centrada y comparación de pilotos

[MIDPOINT](MIDPOINT_RESULTS.md) cubrió las 208 ventanas. En el control
válido U aceptó 34 de 76 y W 53, con 19 recuperaciones y cero pérdidas.
Las recuperadas tuvieron menor coherencia de pilotos y mayor dispersión
que los éxitos comunes. El segundo reinicio perdió dos registros de la
primera copia. Falló el control 1/2 y quedaron cerradas las series. Se
mantiene la regla de rechazo. [Potencia y dispersión](MIDPOINT_GAIN.md)
y [prefijo y calidad](MIDPOINT_PREFIX.md).


## Mismas señales, dos pesos y primer deterioro tardío

[PACED](PACED_RESULTS.md) conservó íntegros los informes de los diez
barridos. Pasaron los dos controles y siete de ocho reinicios, con veto
de sondeo en A2. En 541 asignaciones U acertó 393 y W 452, con 59
recuperaciones. [La dispersión de las magnitudes](PACED_PILOTS.md)
distinguió mejor los resultados dentro de una sesión que el piloto
final en 7/7 sesiones comparables para U y 4/5 para W. [En parejas
separadas por 5,76 segundos](PACED_TIME.md), 58 de 60 pérdidas W
terminaron sin detectar prefijo. La asociación requiere contraste con
la misma captura. Sin dictamen de repetibilidad ni continuidad.


## Inicio de lectura durante un hueco del prefijo

[COAST](COAST_RESULTS.md) comparó dos inicios de lectura sobre las
mismas muestras y el mismo método de ponderación. En el único control
completo se aceptaron 79/80 en las dos rutas y faltó una asignación
común aun con detección del prefijo. Hubo 21 cambios efectivos del
inicio. T11 mejoró en 14 y la dispersión de magnitudes L bajó en 10.
Ambas mejoraron en seis, sin discordancias de lectura. El segundo
control terminó en el lector antes del primer sondeo recibido.
Control técnico FAIL 1/2, sin abrir las series ni declarar efectos
sobre los fallos o sobre intervalos largos. [Verificación](COAST_INTEGRITY.md).

## Inicio y calidad en las mismas capturas

[TIDE](TIDE_RESULTS.md) obtuvo 2/2 controles y 7/8 reinicios admisibles.
Retener el desplazamiento del prefijo durante sus huecos pasó de
521 a 548 SIB1 válidos en 560 comparaciones. Se recuperaron 21 con
asignación común y mejora simultánea de pilotos y dispersión en todas,
20 de un solo reinicio. [Fase](TIDE_PHASE.md), [antecedente](TIDE_PREFIX.md)
y [verificación](TIDE_INTEGRITY.md). Sigue sin demostrarse repetibilidad
o continuidad a 40 ms. En 11 de las 12 pérdidas de la segunda ruta
faltaba la asignación aun con un candidato SF5.

## Fallo de inicialización al observar el control

[FOCAL](FOCAL_RESULTS.md) documenta dos reservas alineadas al inicio
de la sincronización. Al menos una falló en ambos intentos. Sin datos
de señal y sin habilitar A/B. [Integridad](FOCAL_INTEGRITY.md).
Se mantiene la pregunta sobre la decisión que precede a la pérdida
de asignación.

[BUOY](BUOY_RESULTS.md) recuperó el arranque y midió la decisión de
control. [Integridad](BUOY_INTEGRITY.md) y [calidad](BUOY_QUALITY.md).
Controles 2/2, serie 5/8, por tanto sin habilitar cambio de formato.
En cinco reinicios A dio 338 y B 382 aceptaciones sobre las mismas
400 oportunidades. En 38 de los 39 rescates con igual asignación
mejoraron T11 y L. En otras 26 lecturas faltó asignación aunque el
barrido encontró un candidato único distinto al elegido. Son 17
instantes, con muestras compartidas entre las dos rutas.


## Control y datos observados en la misma señal

[PRISM](PRISM_RESULTS.md) midió también pilotos y dispersión de los
símbolos de control en los huecos sin asignación. Pasaron 2/2 controles
y 4/8 reinicios. En 320 comparaciones hubo 235 SIB1 válidos con el
inicio nominal y 280 al conservar el último desplazamiento disponible.
En los cuatro reinicios de ambas rutas, mayor coherencia de pilotos
tardíos y menor dispersión de datos caracterizaron los aciertos frente
a los agotamientos. Las medidas de control no los distinguieron con
la misma consistencia. [Contraste de calidad](PRISM_QUALITY.md),
[fase y tiempo](PRISM_TIME.md), [vetos y revisión](PRISM_INTEGRITY.md).
Se conserva el resultado negativo sobre la continuidad.

## Qué aporta el piloto intermedio

[SEVEN](SEVEN_RESULTS.md) probó si renovar el canal en el símbolo 7
ayudaba a los símbolos posteriores. El primer control fue vetado
al leer el tercer sondeo. En el único completo las dos rutas leyeron
62/80, con tres recuperaciones y tres pérdidas. En las 77 asignaciones
comunes la mediana de la diferencia de coherencia tardía fue +0,00340
y la de la dispersión L fue −0,00238. El signo de la primera cambió
según la fase. La dispersión inicial subió 0,03030 entre observaciones
a 5,76 s de distancia. El control 1/2 impidió abrir la serie. Se
conserva la variante anterior. [Calidad](SEVEN_QUALITY.md),
[trazabilidad](SEVEN_INTEGRITY.md) y [antecedentes](SEVEN_BASELINE.md).

## ¿Cuándo cambia la calidad al inicio del mensaje?

[LEAD](LEAD_RESULTS.md) detectó mayor dispersión durante el fallo en
siete de ocho reinicios comparables de la ruta nominal. Antes del
fallo la relación fue menos consistente. [EARLY](EARLY_RESULTS.md)
utilizó en el ESP32-S3 la referencia de s4 para corregir la primera
parte del mensaje. Los dos controles físicos quedaron vetados por
cobertura insuficiente y por un error de temporización respectivamente.
La serie principal quedó sin iniciar. El efecto sigue indeterminado.
[Protocolo y criterios](EARLY_PROTOCOL.md).
