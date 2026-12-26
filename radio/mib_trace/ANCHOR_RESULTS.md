# Corrección previa a la FFT mediante pilotos de la asignación

[Protocolo y referencias](ANCHOR_PROTOCOL.md) · Datos de la placa (`anchor.json`, archivo local) · [Recuento](anchor_metrics.py)

Se compararon parejas de observaciones alternadas en cada adquisición.
En ambos brazos se combinan las observaciones compatibles cuando falta
la primera lectura. A conserva la estimación original y B añade una
corrección calculada con las primeras ocho posiciones del reinicio.
Las cifras se obtuvieron del receptor físico, sin muestras simuladas.

| Reinicio | Ajuste Hz | A /22 | B /22 | Mensajes A /44 | Mensajes B /44 | Giro mediano absoluto A / B en mrad |
|---:|---:|---:|---:|---:|---:|---:|
|1|−71|22|20|35|27|217 / 460|
|2|−71|22|22|33|32|182 / 271|
|3|250|4|20|4|32|1007 / 351,5|
|4|−222|20|22|22|38|487 / 204,5|
|5|−785|0|21|0|21|2452,5 / 316|
|6|277|1|22|1|29|900 / 227|
|7|528|0|20|0|24|1697,5 / 252|
|8|622|0|18|0|24|1953 / 244|

Las 64 posiciones iniciales tuvieron 64 asignaciones y 19 lecturas.
Entre las 704 posiciones restantes, A obtuvo 331 asignaciones y B 344.
A cubrió 69/176 parejas y B 165/176. Diferencia de 54,55 puntos
porcentuales, seis victorias, un empate y una pérdida para B.
Las primeras lecturas fueron 39 y 90 respectivamente. Las sumas efectivas
dieron 29/118 frente a 71/80. La selección de sumas depende de los fallos
previos. Su tasa aislada no permite atribuir una ganancia a la suma.
Los 760 intervalos de dos pasos estuvieron entre 39,9997375 y 40,0000167 ms
del reloj del receptor. Sin vetos SF6 ni mediciones inválidas.

La mediana de |ángulo| pasó de 916 a 288,5 mrad. D0 pasó de 0,3937 a
0,3900 y D1 de 0,39345 a 0,3905. Las coherencias F01, F23 y T01 fueron
0,4360, 0,5294 y 0,4504 en A frente a 0,41375, 0,5449 y 0,4521 en B.
La magnitud del giro cambió mucho más que la forma de la constelación.
En dos reinicios con giro inicial bajo, el giro aumentó en B.
El efecto es compatible con un error de fase compensable. No determina
qué parte proviene del oscilador, del reloj de muestreo o de la propagación.
El ángulo es periódico y la estimación tiene ambigüedad de 2 kHz.

## Reproducción

~~~text
python -B anchor_host.py anchor.json
python -B anchor_metrics.py anchor.json
~~~

Se comprobó que el código de la capa física es idéntico al de QUALITY.
La diferencia está en cómo se configura el receptor antes de las FFT.
Se conservan solo contadores. Ni el porcentaje de parejas ni el ensayo
alternado acreditan continuidad prolongada o registro celular.
Sol D confirmó la selección de B. Las 30 diferencias entre 333 comparaciones de contenido correspondieron al avance esperado de hyperSFN. El margen mínimo de programación fue de 898,38 µs.
