# Concordancia de signos y dispersión de los símbolos

[Protocolo previo](SIGN_PROTOCOL.md) · [Cálculos](sign_metrics.py) · [Contraste anterior](PORTS_RESULTS.md)

En los datos de PORTS actualizar los cuatro puertos redujo más la
dispersión que actualizar solo los dos primeros. Las primeras lecturas
válidas no siguieron ese mismo orden. Se diseñó una prueba para
comprobar si los signos de las componentes repetidas permitían explicar
esa diferencia. Una menor dispersión de las magnitudes puede coexistir
con signos erróneos.

## Comparación

Las dos rutas usan los mismos pilotos hasta terminar el séptimo símbolo
numerado desde cero. La ruta A mantiene el ajuste temprano de los
puertos 2 y 3. B lo renueva en el símbolo 8. Las dos se evalúan sobre
las mismas muestras y solo la programada contribuye a la decisión. En
ambas se renuevan los puertos 0 y 1 en el símbolo 4. Las referencias
de prueba de los puertos 2 y 3 quedan fuera del ajuste.

El cambio de signo se comprueba entre las dos observaciones de la misma
posición codificada, empleando el índice circular real y corrigiendo el
signo de aleatorización ya generado en la placa. La comparación se hace
antes de cuantificar o sumar lecturas. Al igual que en
[REPLICA](REPLICA_RESULTS.md), la concordancia no identifica el signo
correcto. Solo se transmiten al ordenador contadores y medidas.

- **D1** cubre la segunda mitad, incluido el símbolo 7.
- **D8** cubre la zona que puede cambiar desde el símbolo 8.
- **Drep** cubre las segundas apariciones en las posiciones repetidas.
- **Contradicción nueva** significa que A coincide con la primera
  observación y B difiere. **Corregida** significa que A difiere y B
  coincide. Son cambios de concordancia respecto a la primera copia.
- **Diferencia de tasas** equivale a nuevas menos corregidas, dividido
  entre las posiciones repetidas donde las tres componentes son distintas
  de cero. Las medidas de dispersión incluyen los ceros.

Después de la calibración, los campos D de QUAL corresponden a la ruta
A y los de SMT a B. El ángulo usado para el seguimiento continúa saliendo
de los pilotos originales. No se han reinterpretado ensayos anteriores.


## Ocho reinicios en el ESP32-S3

Registro (`sign.json`, archivo local) · Imagen (`sign.bin`, archivo local)

Cada cifra de cambio se calcula como mediana de las diferencias de B
menos A sobre las mismas muestras. La última columna de cambio usa
puntos porcentuales. Una cifra negativa en contradicciones significa
mayor acuerdo de B con la primera copia.

| Sesión | Asignaciones | ΔT23 | ΔD1 | ΔD8 | ΔDrep | Δ contradicción | Primeras A y B /22 | Parejas A y B /22 | Saltos |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|1|87|+0,0407|−0,0132|−0,0147|−0,0122|−0,61|14 y 17|22 y 22|2|
|2|82|+0,03875|−0,0087|−0,00975|−0,01215|−0,98|6 y 5|16 y 19|4|
|3|87|+0,0551|−0,0115|−0,0134|−0,0138|−0,76|7 y 9|16 y 18|8|
|4|83|+0,0460|−0,0112|−0,0126|−0,0108|−1,21|13 y 18|22 y 22|4|
|5|84|+0,0481|−0,00985|−0,0111|−0,0095|−1,06|14 y 20|22 y 22|0|
|6|85|−0,0059|−0,0148|−0,0166|−0,0160|−0,76|15 y 17|21 y 22|0|
|7|85|+0,0264|−0,0118|−0,0135|−0,0151|−1,97|16 y 18|21 y 22|0|
|8|86|−0,0022|−0,01415|−0,01505|−0,0136|−1,14|13 y 18|21 y 22|1|
|Total o mediana|679|+0,0302|−0,0116|−0,0131|−0,0133|−1,06|98 y 122|161 y 169|19|

En las 679 asignaciones se midieron 1.632 componentes, con el comienzo
del símbolo 8 en el índice 864. Se recorrieron 972 posiciones distintas
y 660 segundas visitas. Las primeras 108 componentes afectadas por el
cambio no tienen repetición. Hubo 448.140 comparaciones, de las que
170 incluían algún cero. Entre las 447.970 restantes, en 123.625
discreparon ambas rutas de la primera copia. B introdujo 16.073
contradicciones y eliminó 21.080. Las tasas globales pasaron de
144.705/447.970 (32,30 %) a 139.698/447.970 (31,18 %). La diferencia
de 5.007 equivale a 1,12 puntos de las comparaciones, con una
ponderación distinta de la mediana por asignación.

| Cambio de Drep | Menos contradicciones | Igual | Más contradicciones |
|---|---:|---:|---:|
| Menor |334|10|95|
| Igual |0|0|1|
| Mayor |154|6|79|

En las 439 asignaciones con menor Drep se introdujeron 9.889
contradicciones y se eliminaron 13.836. Hay 95 casos en que una
constelación menos dispersa coincidió con más contradicciones, pero
el balance general favoreció el acuerdo.

## Calidad de las primeras lecturas

| Ruta | Resultado | Casos | T23 | D1 | D8 | Drep | Contradicción |
|---|---|---:|---:|---:|---:|---:|---:|
| A | Válida |98|0,6358|0,3632|0,3656|0,3628|29,70 %|
| A | Fallida |71|0,5506|0,4226|0,4217|0,4235|35,96 %|
| B | Válida |122|0,66475|0,36190|0,3600|0,36025|30,17 %|
| B | Fallida |48|0,6230|0,41255|0,41005|0,4059|36,21 %|

Hubo siete primeras oportunidades sin asignación para A y seis para B.
Las primeras lecturas correctas por modo y paridad de entrenamiento
fueron las siguientes, sobre 44 posiciones por celda.

| Modo | Paridad | A | B |
|---|---|---:|---:|
|2|0|24|32|
|2|1|27|32|
|3|0|26|28|
|3|1|21|30|

Durante calibración se obtuvieron 10 mensajes en 64 oportunidades,
con 62 asignaciones. Después se confirmaron 234/352 mensajes de A y
252/352 de B. Hubo 59 lecturas válidas tras 67 combinaciones en A y
42 de 45 en B. Siete reinicios favorecieron a B en la primera lectura.
El contraste de T23, D1, D8, Drep y signos fue favorable conjuntamente
en seis reinicios. Las otras dos sesiones tuvieron menor T23.

## Límites del resultado

Las 1.536 copias de telemetría de los 768 intentos llegaron con su CRC32
correcto y sin diferencias entre copias. Los controles de aplicación
del tratamiento y los recuentos quedaron íntegros. Se conservaron
741/760 intervalos de dos pasos y hubo 19 de seis pasos. Diecisiete
saltos siguieron a una asignación sin CRC válido. Esto no identifica la
causa temporal. Una raíz alternativa del control secundario de SF5 en
el reinicio 7 alcanzó 0,290399 frente al límite 0,25. La fase principal
que gobierna la adquisición no tuvo ese conflicto.

**FAIL para una conclusión confirmatoria.** El patrón descriptivo
favorece la concordancia. Los dos incumplimientos impiden confirmar
una de las hipótesis según el protocolo. No se evaluó promoción de
firmware. Monogoto siguió sin eventos nuevos ni sesión de datos.

~~~text
python -B sign_host.py sign.json
python -B sign_metrics.py sign.json
~~~


## Comprobación independiente D

Sol volvió a generar las dos unidades C en memoria y comprobó las
secciones cargables del ELF y la imagen. Reconstruyó los paquetes y los
recuentos por separado. **PASS de integridad y reproducibilidad de los
archivos. FAIL de confirmación.** La auditoría no releyó la placa. Se
inspeccionaron 768 posiciones tanto en SF5 como en el control SF6. Seis
saltos ocurrieron entre las dos lecturas de una pareja. En cinco se
perdió la oportunidad de combinar dos asignaciones tras el primer fallo.

Para una misma sesión, ruta, fase, RV, asignación, K y CFI, se compararon
todas las primeras lecturas válidas con todas las primeras fallidas. Los
empates suman medio punto. En la ruta B, la lectura válida presentó menos
contradicciones en 485,5/545 comparaciones (89,1 %), menor dispersión D1
en 427,5/545 (78,4 %) y mejor T23 en 289/545 (53,0 %). En A las cifras
fueron 685,5/779 (88,0 %), 675/779 (86,6 %) y 483/779 (62,0 %). Estas
comparaciones reutilizan observaciones y no son ensayos independientes.
La medida de los pilotos por sí sola separa peor ambos resultados que la
coherencia de los símbolos repetidos en esta muestra.


### Consistencia de la comparación dentro de cada sesión

Al separar las primeras lecturas con y sin éxito en cada reinicio y
cada ruta, las medianas de contradicciones y D8 fueron menores entre los
aciertos en las 16 comparaciones. En el reinicio 2 de la ruta B, la
mediana T23 resultó 0,4868 en cinco aciertos y 0,6613 en quince fallos.
Las contradicciones correspondientes fueron 28,18 % y 37,58 %. Para A,
T23 fue 0,5807 y 0,6060, y las contradicciones 34,19 % y 36,67 %. Es
una lectura descriptiva por reinicio. Algunas celdas contienen un solo
fallo. La comparación estratificada anterior conserva fase y RV.
