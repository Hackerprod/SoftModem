# PBCH · Auditoría offline del caso 1093

**El segundo decodificador reproduce el falso positivo.** La palabra de 40 bits elegida por el receptor en el segmento 2 coincide con el único óptimo circular para ese segmento. Es una coincidencia del CRC con una máscara válida bajo una identidad de celda equivocada. El resultado no demuestra un defecto del algoritmo del receptor. La exigencia de rechazar todos los PCI incorrectos sigue fallando.

## Controles y método

Astra propuso el contraste, Sol fijó los criterios, Luna construyó la referencia y Sol revisó la reproducción. Se conservaron los [1936 casos sintéticos originales](../protocol.json), el orden de segmentos, la política de contenido cero y la comprobación de campos. El receptor original calcula tres vueltas y devuelve la primera aceptación bruta. La [referencia C++](exact.cpp) calcula la máxima correlación con cierre circular para los 64 estados iniciales. Cuenta todos los caminos óptimos y selecciona la menor palabra de 40 bits en caso de empate, antes de calcular el CRC. Se examinaron 7744 segmentos, siempre cuatro por entrada. Los 64 estados y las rutas empatadas no añaden ensayos CRC. Se contrasta una sola palabra por segmento. [Reglas](protocol.md) y [resultados por segmento](scores.txt).

## Denominadores del receptor original

Se reconstruyó el recorrido del bucle a partir del primer retorno en [results.jsonl](../results.jsonl) y del orden 1, 2, 4 puertos en dl_rar.c. Si no hubo retorno se probaron cuatro segmentos y doce comparaciones. Con retorno en el segmento s, contado desde 0, se probaron s + 1 segmentos y 3s más la posición de la máscara aceptada, contada desde 1. El contenido cero no detiene el bucle.

| Clase | Entradas | Segmentos visitados | Comparaciones de máscara | Retornos brutos | Utilizables |
|---|---:|---:|---:|---:|---:|
| Válidos | 576 | 1440 | 3744 | 576 | 576 |
| PCI erróneo | 576 | 2303 | 6908 | 1 | 1 |
| CRC alterado antes de codificar | 576 | 2304 | 6912 | 0 | 0 |
| Ancho reservado | 192 | 480 | 1248 | 192 | 0 |
| Contenido cero | 12 | 48 | 144 | 0 | 0 |
| Silencio | 4 | 16 | 48 | 0 | 0 |
| Total | 1936 | 6591 | 19004 | 769 | 577 |

Cada clase tiene una construcción diferente. No se usan las 19004 comparaciones como ensayos independientes de falsos positivos. Los PCI erróneos incluyen 576 entradas distintas y 504 PCI de destino. El corte anticipado omite el segmento 3 y la tercera comparación del segmento 2 del caso 1093.

## Qué pasó en el caso 1093

El control positivo 1092 devuelve 50 PRB, SFN 439 y un puerto. El control 1094 con un bit del CRC alterado se rechaza. En 1093 cambia la identidad sintética de 364 a 365 sin cambiar la señal. Se separa la decisión por segmento del orden de búsqueda.

| Segmento | Correlación de referencia sobre 480 | Rutas óptimas | Síndrome de la ruta seleccionada |
|---|---:|---:|---|
| 0 | 146 | 5 | A6DE |
| 1 | 148 | 1 | 8188 |
| 2 | 136 | 1 | FFFF |
| 3 | 138 | 2 | 2E1D |

El segmento 2 no tiene la puntuación más alta de los cuatro. Es el primero que cumple la comprobación. La [traza original](trace1093.txt) devuelve en ese segmento la palabra `23C3FC4DFD`. Para los primeros 24 bits, `23C3FC`, el CRC calculado es `B202`. Su XOR con los 16 bits recibidos, `4DFD`, da `FFFF`, la máscara de dos puertos. La lectura devuelve 15 PRB y SFN 962 y supera usable. El receptor original no llegó al segmento 3. No se midió coherencia entre bloques.

## Qué permite decir la probabilidad

Si el síndrome de una palabra errónea fuera uniforme entre 65536 valores, tres máscaras distintas y mutuamente excluyentes darían 3/65536 por segmento. El recorrido máximo prefijado para los PCI incorrectos es 576 × 4 = 2304 segmentos. Con marginales uniformes, el número esperado de coincidencias brutas en el recorrido completo sería 0,10547 y la cota de unión para al menos una sería 10,55 %. Suponiendo además independencia entre segmentos, 1 − (1 − 3/65536)^2304 da 10,01 %. Los 2303 segmentos realmente recorridos dependen del resultado y no fijan el tamaño del cálculo previo.

**Ese 10,01 % es ilustrativo.** Para la referencia exacta se observaron 1826 síndromes distintos en 2304 segmentos de PCI incorrecto y 2956 pares con igual síndrome, sumando n(n−1)/2 por valor. Bajo independencia y uniformidad se esperarían unos 40,48 pares. La estructura de los vectores no respalda tratar esas oportunidades como sorteos independientes y uniformes. Esos pares incluyen cualquier síndrome, no solo las máscaras válidas. El dato empírico de una lectura utilizable entre 576 entradas no estima una tasa de campo. No se presupone una segunda validación independiente al repetir una entrada idéntica.

## Plan pasivo pendiente de revisión

1. Fijar por adelantado sesiones, duración, reglas de aceptación, límites de almacenamiento y una ejecución de control que mida el coste de instrumentación. Contar desde el primer intento, también si falla la adquisición.
2. Retener localmente solo los elementos de difusión PBCH necesarios antes de la ecualización, los 480 valores posteriores y los indicadores por etapa. Usar identificadores de ensayo y tiempos relativos. Excluir canales privados, ubicación, credenciales y capturas de banda completa.
3. Reproducir exactamente los mismos bloques y sus vecinos en ambas implementaciones. Comparar posiciones, estimaciones de canal, valores ecualizados, segmento, palabra, CRC, política de uso y coherencia entre bloques. Conservar también fallos y empates. Si falta una entrada comparable, marcar la etapa como no observable.

El análisis de símbolos ideales no localiza las pérdidas físicas. No hubo medición nueva, modificación del receptor desplegado, acceso al dispositivo, emisión ni autenticación. El plan no se ejecutó.

## Contraste reproducible

[Comparación completa](comparison.json) y [método de reproducción](README.md). Se recodificaron las 7744 soluciones de referencia para verificar las puntuaciones. Hubo 3879 segmentos con varias rutas óptimas. En los 1936 casos, el resultado de la primera aceptación o rechazo coincidió campo por campo con el original. Eso no implica que siempre se eligiera el mismo recorrido. En el caso 1093 las puntuaciones circulares de las palabras del receptor en los segmentos 0 y 1 fueron 134 y 132, inferiores a los máximos 146 y 148. Ambos métodos rechazaron esos segmentos. En el 2 eligieron la misma palabra óptima. No se ajustó ningún umbral.

**Sol D** confirmó por programación dinámica independiente las puntuaciones y multiplicidades del caso 1093, verificó los denominadores y las 1936 decisiones. PASS de reproducibilidad. FAIL del requisito de rechazo universal de PCI incorrecto. Sin evidencia de un defecto específico causado por la aproximación del decodificador en este falso positivo.
