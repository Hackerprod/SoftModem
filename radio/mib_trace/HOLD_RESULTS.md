# Validación continua de la corrección congelada

[Protocolo](HOLD_PROTOCOL.md) · Datos reales (`hold.json`, archivo local)

| Reinicio | Hz | Éxitos iniciales /8 | Lecturas /96 | Asignaciones /96 | Parejas /48 | Bloques /12 | Móviles /89 | Racha máxima | Primeros y últimos 8 ángulos, mediana firmada en mrad |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|1|−104|3|33|93|32|12|85|11|247,5 → 732|
|2|81|0|20|95|20|8|58|26|396,5 → 915|
|3|−642|0|21|85|21|8|60|36|170,5 → 751|
|4|412|0|44|91|43|12|89|4|−124,5 → 330,5|

La calibración tuvo 28 asignaciones sobre 32 capturas, con tres lecturas
válidas. Hubo 28 intervalos iniciales y cuatro de transición. En las
384 capturas siguientes se obtuvieron 118 mensajes SIB1 válidos y 116
parejas con alguna lectura. De las 159 sumas, 100 terminaron en mensajes
válidos. Los 380 intervalos internos midieron 39,9997167 a 40,0000000 ms.
No se observaron vetos SF6. Solo el cuarto reinicio cumplió la continuidad
prevista. En el primero se cubrieron los 12 bloques fijos y aun así se
acumularon 11 fallos contiguos. El ángulo residual creció en los cuatro
reinicios. La causa física de la deriva sigue abierta.

~~~text
python -B hold_host.py hold.json
python -B hold_metrics.py hold.json
~~~

El informe de integridad admite una serie completa aunque falle la
continuidad. El análisis de continuidad devuelve código 2 cuando falla.
Sol D confirmó 1/4. La tabla usa los ocho primeros y últimos ángulos válidos. En los últimos ocho índices de R2 se midieron siete ángulos con mediana 958 mrad. Las lecturas por mitad del tramo corregido fueron 20→13, 18→2, 18→3 y 22→22.
