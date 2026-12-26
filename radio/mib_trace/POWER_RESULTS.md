# Peso de los símbolos según la potencia del canal

[Plan previo](POWER_PROTOCOL.md) · Registro físico (`power.json`, archivo local)

En cada pareja de lecturas se mantuvo el mismo seguimiento móvil de la
fase. A conservó la normalización inicial. B ponderó la fiabilidad por
la relación entre la potencia estimada de los dos canales de cada pareja
de símbolos y la media del conjunto asignado. Se midieron D0 y D1 antes
de aplicar ese peso. La intervención no puede modificar directamente esas
dos medidas.

| Reinicio | Parejas A /22 | Parejas B /22 | SIB1 A /44 | SIB1 B /44 | Giro absoluto A y B, mediana en mrad |
|---|---:|---:|---:|---:|---:|
|1|15|20|15|22|321 / 437|
|2|0|0|0|0|Sin medición|
|3|0|0|0|0|Sin medición|
|4|11|8|12|9|422 / 341|
|5|13|20|14|22|355 / 362|
|6|13|18|13|21|250 / 300|
|7|18|21|18|22|468 / 362|
|8|19|19|21|27|284 / 286,5|

Se observaron 89 y 106 aciertos en las 176 parejas previstas por brazo.
De las 132 parejas que efectivamente comenzaron en cada brazo, 67,4 % y
80,3 % tuvieron al menos una lectura válida. Las lecturas estrictas fueron
93 y 123 sobre 352 previstas por brazo. Los primeros intentos aportaron
15 y 38 lecturas. De las 97 y 73 sumas realizadas, 73 y 66 fueron
válidas. El uso de la suma depende del resultado anterior.

El segundo y tercer reinicio registraron confirmaciones del MIB,
pero ningún acierto en dos sondeos iniciales a 40 MS/s por reinicio.
El control impidió iniciar SIB1. No aportaron muestras ecualizadas.
Se contaron 570 intervalos de dos pasos de 760 previstos, entre 39,9997 y
40,0000 ms en el reloj de la placa. Sin vetos de SF6, discordancias ni
errores en las 519 asignaciones incluida la calibración.

| Medida | A | B |
|---|---:|---:|
| Asignaciones posteriores a la calibración |239|235|
| Componentes recortadas |155 de 390.048|1 de 383.520|
| Componentes cuantizadas a cero |18.707|25.646|
| Giro absoluto mediano en radianes |0,345|0,349|
| Dispersión inicial mediana |0,4138|0,4204|
| Dispersión final mediana |0,4125|0,4205|

**Selección fallida.** La diferencia fue de 17 parejas con cuatro
victorias, una derrota, un empate con lecturas y dos reinicios sin
oportunidades. Se exigían 18 parejas, cinco victorias y los 760 intervalos.
La reducción de recorte viene acompañada de más componentes pequeñas
truncadas a cero. No se identifica el mecanismo causal de la mejora.

~~~text
python -B power_host.py power.json
python -B power_metrics.py power.json
~~~

El segundo comando devuelve 2 por el incumplimiento del criterio.
No hubo transmisión intencionada ni sesión de datos en Monogoto.

Sol D verificó el vínculo entre el registro, la imagen y el ELF, la
reconstrucción de la fase y los recuentos. **PASS de integridad y
FAIL de selección.** De las 132 parejas observadas por brazo, al menos
una asignación apareció en 128 para A y 129 para B. En los dos barridos
sin oportunidades se observaron 21 confirmaciones de la rama objetivo
del MIB por reinicio. La condición previa de sondeo impidió entrar en
SIB1. No se modificó ni se reemplazó ningún reinicio.
