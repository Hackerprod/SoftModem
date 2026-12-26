# Diagnóstico de la sincronización secundaria en el ESP32-S3

[Plan de medición](SSS_PROTOCOL.md) · [Fuentes y reproducción](SSS_README.md) · [Huellas](SSS_SHA256SUMS)

## Resultado principal

En los 12 reinicios de las dos primeras series hubo 10 adquisiciones firmes, una provisional y una sin selección. Las firmes programaron y capturaron 240 oportunidades. En 32 no se obtuvo un pico primario elegible. Las 208 restantes permitieron evaluar la sincronización secundaria (SSS) sobre la misma señal con cuatro cálculos. La decisión del dispositivo siguió usando el original.

| Resultado sobre las 208 comparaciones firmes | Original | Normalización usada en adquisición |
|---|---:|---:|
| Solo puntuación baja | 113 | 56 |
| Solo margen insuficiente | 0 | 4 |
| Fallan los dos criterios | 58 | 34 |
| Aceptada la hipótesis esperada | 37 | 114 |

La regla exige una puntuación de al menos 0,4 y una ventaja de al menos 1,8 veces sobre el segundo. Los 171 rechazos originales incumplieron el primer requisito. Reducir solo el margen no recuperaría ninguno. En 113 de ellos la ventaja ya era suficiente. En otros 58 también falló el margen. De estos últimos, en 31 la hipótesis esperada seguía primera, en 5 quedó segunda y en 22 por debajo. Estos son resultados de correlación, sin medición independiente de potencia o de relación señal a ruido.

La normalización de adquisición divide la contribución de cada subportadora por una estimación de la amplitud del canal con un suelo de potencia. Así reduce el peso relativo de las subportadoras más fuertes. En seguimiento se aplicaba la ponderación original. Manteniendo el mismo pico, frecuencia, fase y conjunto de candidatos, la normalización habría añadido 78 aceptaciones (75 por sola puntuación y 3 por ambos fallos) y perdido una. El saldo fue positivo en las diez sesiones firmes. La mediana de la puntuación máxima pasó de 0,3283 a 0,4153. El control con subportadoras permutadas no superó ambos requisitos en ninguna de las 208. Esa permutación no estima la tasa de falsos positivos en el entorno real.

Mover la lectura al tiempo nominal manteniendo la frecuencia refinada y la ponderación original habría recuperado una aceptación y perdido 20. La posición medida aportó información útil. En la sesión provisional se aceptaron 6 de 23 con el cálculo original y 13 con normalización. Se contabiliza por separado.

## Contraste con el MIB

En el mismo pico medido, la rama 7 produjo 38 lecturas válidas del MIB, incluidas 29 confirmadas con otra lectura coherente. De las 38, solo 11 coincidieron con una aceptación SSS original. Hubo 25 rechazadas solo por puntuación y 2 por ambos criterios. La normalización habría aceptado 25 de 38. Son comparaciones entre decisiones simultáneas. Los cálculos alternativos no alimentaron el decodificador. Estas cifras no miden una mejora causal de la continuidad del MIB.

## Controles

Los 12 casos sintéticos en PC incluyeron un solo candidato, dos señales con igual amplitud, ruido, otra mitad de trama, energía nula, ventana no disponible y un barrido de ruido. La mezcla dio 0,4791 frente a 0,4754 y falló solo el margen. El último nivel de ruido dio 0,3764 frente a 0,1551 y falló solo la puntuación. Con energía nula se excluye el caso aunque la comparación entre dos ceros cumpla aritméticamente el margen. El generador comparte las secuencias del receptor. Los detalles y límites figuran en el protocolo.

## Registro por reinicio

Cada fila separa las mediciones firmes (strict), provisionales (weak) y sin selección (none). La mediana del salto se expresa en tramas de 10 ms. Los cambios positivos y negativos corresponden a aceptaciones ganadas y perdidas al aplicar la normalización sobre el pico medido. El MIB se cuenta una vez por oportunidad en la rama 7.

|Serie|N|Selección|Ráfagas|Slots|Salto|Sin captura|Sin PSS|Inválidas|Solo nivel|Solo margen|Ambos|Otra|Aceptadas|Pares|Normalizadas|Gana|Pierde|MIB|Errores|
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|sss_a|1|strict|16|24|34|0|2|0|11|0|7|0|4|22|14|10|0|4|0|
|sss_a|2|strict|7|24|35|0|0|0|11|0|8|0|5|24|10|5|0|0|0|
|sss_a|3|strict|46|24|33|0|10|0|6|0|6|0|2|14|5|3|0|1|0|
|sss_a|4|strict|8|24|34|0|4|0|10|0|5|0|5|20|13|8|0|5|0|
|sss_a|5|weak|72|24|35|0|1|0|12|0|5|0|6|23|13|7|0|3|0|
|sss_a|6|strict|21|24|34|0|4|0|12|0|4|0|4|20|14|10|0|5|0|
|sss_b|1|strict|16|24|34|0|2|0|14|0|6|0|2|22|12|10|0|4|0|
|sss_b|2|strict|19|24|34|0|4|0|10|0|6|0|4|20|11|7|0|4|0|
|sss_b|3|none|72|0|-|0|0|0|0|0|0|0|0|0|0|0|0|0|0|
|sss_b|4|strict|9|24|33|0|5|0|12|0|5|0|2|19|9|8|1|7|0|
|sss_b|5|strict|33|24|35|0|0|0|10|0|7|0|7|24|13|6|0|5|0|
|sss_b|6|strict|19|24|33|0|1|0|17|0|4|0|2|23|13|11|0|3|0|
|cross_a|1|strict|37|24|50|0|0|0|16|0|6|0|2|24|13|11|0|1|0|
|cross_a|2|strict|39|24|51|0|4|0|10|0|6|0|4|20|12|8|0|7|0|
|cross_a|3|strict|50|24|51|0|6|0|10|0|4|0|4|18|9|5|0|0|0|
|cross_a|4|strict|38|24|51|0|3|0|10|0|6|0|5|21|13|8|0|8|0|
|cross_a|5|strict|28|24|50|0|4|0|10|0|6|0|4|20|11|7|0|0|0|
|cross_a|6|strict|8|24|49|0|2|0|16|0|5|0|1|22|16|15|0|5|0|

## Verificación en seis sesiones nuevas

Las seis adquirieron de forma firme. De 144 oportunidades, 19 no tuvieron pico primario elegible. Las 125 restantes fueron válidas en las ocho combinaciones de posición, frecuencia y ponderación. Se confirmó el patrón sin cambiar los umbrales. En el original, 72 fallaron solo por puntuación, 33 por ambos motivos y ninguna solo por margen. En los 33 fallos de margen el segundo candidato difería del ganador en grupo. Diez diferían solo en grupo, nueve también en formato, diez también en mitad de trama y cuatro en las tres propiedades. Esto describe hipótesis matemáticas competidoras y no demuestra la presencia de otras estaciones.

| Posición y frecuencia | Original | Normalizada |
|---|---:|---:|
| Pico medido y frecuencia refinada | 20 | 74 |
| Pico medido y frecuencia base | 14 | 77 |
| Tiempo nominal y frecuencia refinada | 1 | 4 |
| Tiempo nominal y frecuencia base | 1 | 8 |

La frecuencia base representa el residuo calculado del ajuste del oscilador. En las 125 comparaciones cambiaron tanto la frecuencia como la posición. Las medianas de las diferencias absolutas fueron 960 Hz y 10 µs. Con el pico medido, usar la base en lugar de la frecuencia refinada perdió seis aceptaciones originales y no ganó ninguna. Con normalización ganó cinco y perdió dos. Esas tres aceptaciones netas no justifican por sí solas retirar el refinamiento. La interacción se calculó como el efecto de cambiar a la frecuencia base en posición nominal menos el mismo efecto en el pico medido. Dio 4,8 puntos porcentuales en el cálculo original y 0,8 con normalización. En la puntuación media del candidato esperado las diferencias de diferencias fueron +0,00122 y −0,00167, respectivamente.

## Total y límites

Los tres registros suman 18 reinicios, 16 firmes, uno provisional y uno sin selección. Las 16 sesiones firmes aportaron 384 oportunidades y 333 mediciones SSS elegibles. De ellas, 185 fallaron solo por puntuación, 91 por ambos motivos, cero solo por margen y 57 pasaron. El candidato esperado era el primero en 295. La normalización habría aceptado 188/333 frente a 57/333, recuperando 132 y perdiendo una. En las 16 sesiones firmes el saldo fue positivo. El control permutado no pasó en ninguna. De 59 lecturas de MIB válidas en la rama 7, 46 coincidieron con rechazos SSS originales. La comparación de puntuaciones sigue siendo descriptiva. Las tramas de una sesión no constituyen réplicas independientes.

La instrumentación consumió tiempo. Las medianas por sesión de los saltos entre oportunidades pasaron de 33–35 tramas en las dos tandas principales a 49–51 en la comparación ampliada. El máximo observado fue 53. La pila libre mínima declarada fue de 10304 bytes y el mínimo de memoria interna libre tras inicializar fue de 34004 bytes. No se declararon errores de captura ni decodificación. La réplica del cálculo coincidió con el original en las puntuaciones y el ganador. Las comparaciones simultáneas permiten identificar el criterio de rechazo, pero no estimar la continuidad a la cadencia normal ni identificar la causa física del canal.

La medida con mayor apoyo es conservar el pico medido, aplicar en seguimiento la normalización que ya usa la adquisición y mantener las dos condiciones originales. Para determinar su efecto sobre el MIB haría falta una prueba en la que esa decisión alimente un seguimiento paralelo con historial independiente, sin el coste de ejecutar los nueve cálculos diagnósticos.

## Dictamen ABCD

Astra propuso el diseño, Sol revisó los criterios y Luna implementó la instrumentación. Sol D verificó de manera independiente los recuentos, los contrastes y la correspondencia entre los binarios y sus ELF. PASS para el diagnóstico de los rechazos. La comprobación de la flash se hizo por separado durante la ejecución. Al cerrar el ensayo se restauró MicroCore con verificación de la imagen y de sus nueve módulos cargados. La huella de la salva GPS coincide con la original.
