# Contraste de sondeos y calidad de ecualización en ESP32-S3

[Protocolo](PROBE_PROTOCOL.md) · Registro físico (`sfprobe.json`, archivo local) · [Criterios de calidad](SMOOTH_PROTOCOL.md)

## Entrada al barrido

Se programó un sondeo de sincronización a 40 MS/s en cada mitad de
trama. En vez de asignarla por la edad aproximada, se registró el índice
entero de la proyección. La fase de decimación 0 siguió siendo la única
que podía habilitar el barrido. La segunda fase se calculó sobre las mismas
muestras, desplazada media muestra de la señal decimada.

| Reinicio | Primer sondeo | PSS en SF0 | PSS en SF5 | Asignaciones tras calibrar | Parejas A /22 | Parejas B /22 | SIB1 A y B /44 |
|---|---:|---:|---:|---:|---:|---:|---:|
|1|SF0|0,7833|0,1023|88|20|22|22 y 42|
|2|SF5|0,6746|0,1068|87|17|21|18 y 35|
|3|SF5|0,7516|0,1223|86|21|22|31 y 38|
|4|SF0|0,6489|0,1601|85|16|19|17 y 26|
|5|SF5|0,7003|0,0865|86|17|20|18 y 28|
|6|SF0|0,9138|0,3111|86|11|21|12 y 26|
|7|SF0|0,8959|0,2658|82|14|19|15 y 25|
|8|SF5|0,8228|0,0761|84|11|18|11 y 19|

**PASS del contraste de arranque.** SF0 superó el umbral en 8/8,
SF5 en 2/8. La referencia secundaria fuerte coincidió en identidad y
mitad en 8/8 SF0 y en 0/8 SF5. Hubo seis aciertos exclusivos de SF0
con ambos órdenes representados, ninguno exclusivo de SF5 y dos aciertos
dobles. El control con raíces alternativas en el mismo retardo quedó
por debajo del umbral, con máximo 0,096457 contando ambas fases.
La fase de media muestra cambió las correlaciones sin cambiar una sola
decisión en los 16 sondeos.

La mediana de pico en fase cero fue 0,7675 en SF0 y 0,1146 en SF5.
La posición relativa del máximo en SF0 quedó entre +3,35 y +7,45 µs
respecto a lo previsto. En SF5, los picos sin validación secundaria no
son referencias fiables para medir retardo. La causa física de esa
asimetría sigue indeterminada. Son sondeos de entrada al barrido.
La información SIB1 se siguió leyendo en SF5.

El coste de las comprobaciones adicionales fue de 303 a 373 ms por
reinicio, mediana de 308 ms, anterior al MIB. Las dos sondas quedaron a
45 ms entre sí en las ocho sesiones. No hay un grupo contemporáneo con
la programación anterior del arranque para medir causalidad entre series.

## Pilotos y dispersión posteriores

Sobre 684 asignaciones fiables poscalibración, la mediana de la
diferencia en cada muestra B menos A fue −0,0296 en D0, −0,0267 en D1
y +0,0790 en T01. Mejoraron 558, 535 y 617 asignaciones respectivamente.
En 464 coincidieron las tres. La mediana de cada diferencia apuntó en
la dirección favorable en los ocho reinicios.

| Reinicio | ΔD0 | ΔD1 | ΔT01 |
|---|---:|---:|---:|
|1|−0,02895|−0,02585|+0,08150|
|2|−0,02590|−0,02150|+0,06600|
|3|−0,03550|−0,03540|+0,08155|
|4|−0,02780|−0,02950|+0,07550|
|5|−0,02795|−0,02725|+0,09815|
|6|−0,03550|−0,03055|+0,08305|
|7|−0,02175|−0,01580|+0,07465|
|8|−0,02885|−0,01960|+0,07165|

En las primeras lecturas válidas frente a fallidas de la rama aplicada,
sin combinar, se obtuvieron las siguientes medianas.

| Rama y resultado | n | D0 | D1 | T01 | F23 original |
|---|---:|---:|---:|---:|---:|
| A válida |41|0,3877|0,3835|0,3218|0,5183|
| A fallida |132|0,42265|0,42335|0,2858|0,38465|
| B válida |102|0,36785|0,36855|0,4043|0,42545|
| B fallida |68|0,40045|0,4123|0,35285|0,39075|

Se registraron 127/176 parejas válidas en A y 162/176 en B, una
diferencia de 35 parejas y 19,9 puntos porcentuales. Hubo 144/352 y
239/352 lecturas. El control tuvo 345 asignaciones y el filtro 339.
Las sumas recuperaron 86/130 en A y 57/65 en B. Las 64 observaciones
de calibración aportaron siete mensajes.

**FAIL de selección completa.** En el octavo reinicio, del índice 79 al
80, pasaron 28.799.883 ciclos, unos 119,9995 ms. La reserva mínima de
despacho fue de −7.854 ciclos, unos −32,7 µs respecto al plazo interno.
Se conservó la fase programada saltando cuatro pasos de la rejilla de
20 ms. La aceptación requería 760 intervalos nominales y hubo 759. No
se activó PROBEHOLD. Este retraso no identifica qué cálculo lo causó.

~~~text
python -B probe_host.py sfprobe.json
python -B probe_metrics.py sfprobe.json
~~~

Monogoto permaneció activo sin sesión ni eventos nuevos durante el ensayo.
No se utilizó ninguna credencial en la placa.
Sol D reprodujo de forma independiente los ocho recuentos de parejas,
las 684 mediciones, los controles y la discrepancia de cadencia. Verificó
el enlace del registro con la imagen y el ejecutable.
