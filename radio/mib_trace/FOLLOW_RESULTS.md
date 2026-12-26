# Ajuste de fase a partir de las ocho posiciones anteriores

[Protocolo](FOLLOW_PROTOCOL.md) · Cruce original (`follow.json`, archivo local) · Continuo (`tracked.json`, archivo local)

## Cruce fijo frente a móvil

La corrección fija A conserva la estimación de las ocho oportunidades
iniciales. B actualiza la estimación al inicio de cada pareja con los
últimos ocho intentos de calibración o B. Las posiciones no recibidas
consumen igualmente un puesto. La selección de pilotos es independiente
de la aceptación del mensaje.

| Reinicio | Parejas A /22 | Parejas B /22 | Mediana absoluta del giro, A / B en mrad |
|---|---:|---:|---:|
|1|18|20|462 / 383|
|2|17|19|283 / 195|
|3|21|21|219 / 247|
|4|17|18|291 / 299|
|5|Sin verificar|Sin verificar|Registro incompleto|
|6|9|15|498 / 252|
|7|19|18|257 / 295,5|
|8|17|16|278,5 / 295|

El quinto reinicio entregó 96 PH, 96 JOIN y 49 QUAL antes de una línea
ilegible. Los registros parciales indican 90 asignaciones y 35 lecturas.
Faltan ANCH y el resumen de sesión. No se puede reconstruir el dato ni
atribuirle una causa física. Se conservó el intento completo disponible.
No hay sustitución. Acreditadas 118 y 127 parejas de las 176 programadas
por brazo, con 154 comprobables por brazo. Cuatro victorias para B, dos
para A y un empate. No se selecciona B. Se verificaron 147 actualizaciones
sin saturación ni retención. La repetición completa de la serie usa la
misma imagen, con una petición de cola de recepción mayor en Windows.

## Serie continua exploratoria

| Reinicio | Ajuste inicial Hz | Iniciales /8 | Lecturas /96 | Parejas /48 | Bloques /12 | Móviles /89 | Racha |
|---|---:|---:|---:|---:|---:|---:|---:|
|1|37|4|30|30|11|80|15|
|2|−266|2|29|29|12|89|7|
|3|145|2|52|43|12|89|4|
|4|515|0|35|34|11|88|8|

Se registraron los 416 intentos, con 32 asignaciones y ocho lecturas
iniciales. Tras la calibración, 146 lecturas de 384 observaciones, 359
asignaciones, 136 de 192 parejas cubiertas y 100 sumas aceptadas de 135
efectivas. Las 188 actualizaciones coincidieron con el cálculo del host,
sin retención ni saturación. Hubo 380 intervalos de dos pasos en la
evaluación y otros 32 en el arranque y la transición. Sin vetos SF6.

Se cubrieron 346/356 ventanas móviles y 46/48 bloques fijos. Solo dos
de los cuatro reinicios cumplieron todos los criterios. La racha de 15
fallos del primer reinicio tuvo 15 asignaciones fiables con una mediana
de giro absoluto de 203 mrad. Un ángulo pequeño no basta para garantizar
la lectura. La coherencia de pilotos F23 fue superior en las primeras
lecturas aceptadas en los cuatro reinicios. Es una asociación exploratoria.

~~~text
python -B follow_host.py follow.json
python -B follow_metrics.py follow.json
python -B tracked_host.py tracked.json
python -B tracked_metrics.py tracked.json
~~~

El primer informe devuelve 1 por la pérdida de telemetría. Las evaluaciones
de selección y continuidad devuelven 2 si no se cumplen los criterios.

## Réplica íntegra de la comparación

Segunda serie (`follow_repeat.json`, archivo local) con el mismo binario, calendario y
criterios. Se completaron los ocho reinicios. A/B por reinicio sobre 22
parejas en cada brazo fueron 7/11, 17/18, 12/19, 22/18, 19/17, 16/19,
15/18 y 21/21. La ganancia fue de 129 a 141 parejas sobre 176, equivalente
a 6,82 puntos porcentuales. La diferencia de 12 parejas no alcanzó las
18 exigidas. B superó a A en cinco sesiones y redujo la mediana de giro
absoluto en siete. Todas las 168 actualizaciones se pudieron validar.

La calibración produjo 14 lecturas sobre 64. Las lecturas totales por
brazo fueron 136/352 y 151/352. Se midieron 759 intervalos de dos pasos
y una espera de seis pasos en el índice 24 del sexto reinicio, equivalente
a 119,99958 ms. No se sustituye el intento parcial anterior ni se combinan
los dos ensayos. La política móvil sigue siendo exploratoria.
