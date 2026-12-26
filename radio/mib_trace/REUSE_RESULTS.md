# Reutilización de la transformación del símbolo de pilotos

[Protocolo](REUSE_PROTOCOL.md) · Verificación física (`reusecheck.json`, archivo local)

El símbolo 1 alimenta la estimación de los puertos 2 y 3 y la lectura
de control. La implementación inicial repetía la transformación del
mismo símbolo dentro de cada comprobación. La nueva conserva las 600
portadoras útiles hasta terminar esa misma comprobación y las descarta.
SF5 y su control SF6 tienen buffers independientes en el tiempo. Las
mediciones de pilotos D0, D1 y T01 se conservaron. El diagnóstico de
signos de REPLICA no intervino en este ciclo.

## Comprobación previa

En dos reinicios el decodificador siguió recibiendo los datos originales.
La placa comparó bit a bit las dos rutas sobre los mismos símbolos.

| Control | Ejecuciones | Portadoras comparadas | Valores blandos comparados | Diferencias |
|---|---:|---:|---:|---:|
| SF5 |192|115.200|185.856|0|
| SF6 |192|115.200|185.856|0|

En cada control se verificaron 14.400 grupos de elementos de recursos
del segundo formato y 8.832 del tercero, con ocho valores por grupo.
La comparación cubrió las 192 capturas, sin recurrir a otra ruta.
Durante el cálculo duplicado se midieron 186/190 intervalos nominales.
El protocolo separaba esta instrumentación del ensayo de continuidad.

## Cruce activo sobre ocho reinicios

Registro de la serie (`reuse.json`, archivo local) · Imagen (`reuse.bin`, archivo local) · [Cálculo](reuse_metrics.py)

Cada variante recibió 176 parejas después de los ocho instantes de
calibración de cada reinicio. Se calcularon ambas ecualizaciones en cada
asignación. Solo el brazo programado alimentó el decodificador. La
comparación de calidad está emparejada muestra por muestra y la de
lectura es un cruce temporal por parejas.

| Reinicio | Asignaciones emparejadas | Cambio D0 | Cambio D1 | Cambio T01 | Parejas A /22 | Parejas B /22 |
|---:|---:|---:|---:|---:|---:|---:|
|1|83|−0,0279|−0,0251|+0,0990|19|22|
|2|86|−0,02345|−0,02765|+0,06615|12|22|
|3|87|−0,0226|−0,0218|+0,1131|17|21|
|4|80|−0,02045|−0,02205|+0,0501|4|12|
|5|87|−0,0393|−0,0376|+0,0842|22|21|
|6|82|−0,01655|−0,01875|+0,07545|18|17|
|7|87|−0,0334|−0,0339|+0,0848|21|22|
|8|85|−0,0265|−0,0211|+0,0759|20|22|
|Total y mediana de diferencias|677|−0,0269|−0,0273|+0,0822|133/176|159/176|

La menor dispersión de ambas mitades temporales y la mayor coherencia
entre pilotos se dieron simultáneamente en 464 de 677 asignaciones.
D0 mejoró en 537, D1 en 538 y T01 en 627. Hubo 341 asignaciones de
352 con la decisión A y 336 de 352 con B. Se validaron respectivamente
166 y 239 mensajes, de los cuales 84 y 57 vinieron de combinar dos
lecturas. Los 64 instantes de calibración se mantuvieron aparte.

### Qué distingue una primera lectura válida de una fallida

Aquí se usa la medida que alimentó al decodificador, sin combinación.
F23 se calcula sobre los pilotos originales de los puertos 2 y 3.

| Estimación | Resultado | Lecturas | D0 | D1 | T01 | F23 |
|---|---|---:|---:|---:|---:|---:|
| Original | Válida |48|0,38365|0,38305|0,46015|0,51195|
| Original | Fallida |120|0,42975|0,42030|0,36440|0,37305|
| Filtrada | Válida |97|0,36790|0,36050|0,53350|0,48480|
| Filtrada | Fallida |71|0,41610|0,42050|0,37670|0,33440|

Hubo 168 primeras lecturas medibles por brazo. Las otras ocho por brazo
quedan en el denominador de las 176 parejas programadas. En el cuarto
reinicio la rama filtrada tuvo 1/20 primeras lecturas válidas, frente a
20/22 en el quinto. Las medianas de D1 fueron 0,4223 y 0,3428, y las
de T01 fueron 0,34905 y 0,59235. Ambos casos forman parte del total.

### Controles

El receptor completó los 760 intervalos de 40 ms con dos pasos y margen
mínimo de 354,44 µs. Se contaron 768 inspecciones de SF5 y 768 de SF6.
La reutilización estuvo activa en todas ellas, sin sustitución ni veto.
En SF0 hubo 8/8 referencias secundarias fuertes y en SF5 ninguna. En
el segundo reinicio, un control de SF5 en el desfase de media muestra
dio una respuesta alternativa de **0,320499** frente al límite de 0,25.
El pico principal fue 0,337115 y la referencia secundaria 0,136860.
La señal del control no intervino en el receptor. El criterio acordado
incluye los dos desfases y excluye la promoción con este resultado.

**FAIL de promoción.** Se mantiene el conjunto completo y queda sin
ejecutar REUSEHOLD. Ninguna sesión de datos ni eventos nuevos del
operador en la comprobación posterior. No se obtuvo prueba de transmisión.

~~~text
python -B reuse_metrics.py reuse.json
python -B quality_contrasts.py reuse.json
~~~


Sol D reconstruyó los cuatro archivos C de las dos imágenes a partir
de los originales y obtuvo identidad byte por byte. Confirmó 760/760
intervalos con dos pasos, entre 39,999729 y 40,000017 ms. Cuatro
excedieron los 40 ms por entre uno y cuatro ciclos del procesador, sin
perder un turno. En la rama filtrada hubo 577 comparaciones entre
una primera lectura válida y una fallida del mismo reinicio, asignación,
fase y versión de redundancia. Otorgando medio punto a empates, el
orden favorable se observó en 464 para D1, 420,5 para D0, 434,5 para
T01, 394 para F23 y 300 para F01. En los ocho reinicios hubo aciertos
y fallos con B. La clasificación de sesiones completas con y sin
lecturas corresponde a la [medición inicial](QUALITY_RESULTS.md).
La consulta al proveedor fue una verificación aparte del informe D.
