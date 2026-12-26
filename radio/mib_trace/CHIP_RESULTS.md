# Continuidad del MIB en el ESP32-S3

[Protocolo](CHIP_PROTOCOL.md) · [Código y reproducción](CHIP_README.md) · [Huellas](CHIP_SHA256SUMS)

## Qué se comparó

Se adaptaron la comprobación del número de trama mediante tiempo y posición del pico, y la ventana robusta de frecuencia de ChipCell. La proyección de la siguiente posición por la mediana de periodos anteriores es una extensión nuestra. La adquisición, el decodificador de MIB y la validación entre tramas proceden del receptor existente. Se usaron aplicaciones temporales de recepción pasiva. No se ejecutó el firmware de estación base de ChipCell. La prueba queda limitada a difusión pública y no acredita conectividad.

Cada fila del registro representa un reinicio. Se distinguen adquisición firme (strict), referencia provisional (weak) y ausencia de selección (none). Los intentos de distintas ramas sobre las mismas muestras se solapan. Las confirmaciones exigen una lectura anterior compatible con el avance de trama y los parámetros del MIB en la misma rama y sesión. Pueden existir huecos entre ambas. Los casos sin oportunidad no sirven para estimar el rendimiento del decodificador.

## Hallazgos

* En la búsqueda amplia (chip) hubo 4 selecciones provisionales de 12 reinicios. De 96 oportunidades, una lectura aislada fue común a CP y nominal. Ninguna referencia posterior pasó el filtro completo. Ocho marcas relativas excedieron la representación original de 32 bits y quedaron ausentes en el registro. Se conservaron los intentos. El firmware usaba 64 bits para el cálculo. Las siguientes dos imágenes registraron los tiempos con 64 bits.
* En la búsqueda localizada (local) hubo 1 selección firme y 5 provisionales de 12 reinicios. La mediana entre oportunidades pasó de 53 tramas en la búsqueda amplia a 14 aquí. Las condiciones físicas entre series pudieron variar. De 144 capturas, 49 no superaron la prueba primaria, 94 no superaron la secundaria y una produjo una referencia aceptada. Esto dejó sin segunda referencia al predictor estricto. Mantener fijo ese único ajuste produjo 0/14.
* En local_b, sesión 4, la corrección de deriva del ciclo anterior obtuvo 2/23 frente a 0/23 de CP sobre las mismas oportunidades. Se confirmaron las lecturas 4 y 14 como pareja separada por 139 tramas. Sus correcciones fueron −10 y −43 muestras. Es una segunda sesión firme favorable contando el ciclo previo. En local_a, sesión provisional 3, CP acertó en las oportunidades 8 y 10 y la posición de la referencia secundaria únicamente en la 10. La lectura individual de esta última rama no constituye una confirmación.
* En probe_a, sesión provisional 2, usar solo el pico como hipótesis temporal produjo 4/22 lecturas y proyectar desde los picos anteriores produjo 4/20. CP obtuvo cero en ambas comparaciones. Hubo cinco oportunidades distintas con algún acierto (5, 7, 9, 10 y 22). Ambas ramas confirmaron 9, 10 y 22. El intervalo entre 10 y 22 incluyó once oportunidades sin confirmación. No se validó la identidad mediante SSS. Una raíz PSS puede ser compartida. En la proyección, la comprobación del tiempo con el pico inferido es interna y no mide ese pico de manera independiente.

## Interpretación de las tablas

Los vectores se leen de izquierda a derecha en orden de rama. 0 usa el prefijo cíclico con respaldo nominal, 1 la posición nominal, 2 la deriva negativa anterior, 3 la referencia actual verificada, 4 la proyección estricta, 5 la proyección con frecuencia calibrada y 6 el primer desplazamiento verificado. Solo probe añade las hipótesis 7 de pico actual y 8 de pico proyectado, sin actualizar la identidad ni la calibración. La última columna numérica de cada vector de cierre corresponde a su última rama. Cierre mide confirmación en la oportunidad 24. Etapas indica PSS insuficiente, SSS insuficiente, identidad o formato incompatible y referencia aceptada. Los tiempos ausentes solo afectan a la reconstrucción en PC.

|Serie|Reinicio|Selección|Ráfagas|Capturas|Mediana en tramas|Tiempos ausentes|Etapas|Intentos|Válidos|Confirmados|Cierre|Errores|
|---|---:|---|---:|---:|---:|---:|---|---|---|---|---|---:|
|chip_a|1|none|72|0|-|0|-|-|-|-|-|0|
|chip_a|2|weak|72|24|54|3|-|24/24/23/0/0/0/0|1/1/0/0/0/0/0|0/0/0/0/0/0/0|0/0/0/0/0/0/0|0|
|chip_a|3|weak|72|24|46|1|-|24/24/23/0/0/0/0|0/0/0/0/0/0/0|0/0/0/0/0/0/0|0/0/0/0/0/0/0|0|
|chip_a|4|none|72|0|-|0|-|-|-|-|-|0|
|chip_a|5|weak|72|24|46|0|-|24/24/23/0/0/0/0|0/0/0/0/0/0/0|0/0/0/0/0/0/0|0/0/0/0/0/0/0|0|
|chip_a|6|none|72|0|-|0|-|-|-|-|-|0|
|chip_b|1|weak|72|24|54|4|-|24/24/23/0/0/0/0|0/0/0/0/0/0/0|0/0/0/0/0/0/0|0/0/0/0/0/0/0|0|
|chip_b|2|none|72|0|-|0|-|-|-|-|-|0|
|chip_b|3|none|72|0|-|0|-|-|-|-|-|0|
|chip_b|4|none|72|0|-|0|-|-|-|-|-|0|
|chip_b|5|none|72|0|-|0|-|-|-|-|-|0|
|chip_b|6|none|72|0|-|0|-|-|-|-|-|0|
|local_a|1|weak|72|24|14|0|5/19/0/0|24/24/23/0/0/0/0|0/0/1/0/0/0/0|0/0/0/0/0/0/0|0/0/0/0/0/0/0|0|
|local_a|2|none|72|0|-|0|0/0/0/0|-|-|-|-|0|
|local_a|3|weak|72|24|14|0|8/15/0/1|24/24/23/1/0/0/14|2/0/0/1/0/0/0|1/0/0/0/0/0/0|0/0/0/0/0/0/0|0|
|local_a|4|none|72|0|-|0|0/0/0/0|-|-|-|-|0|
|local_a|5|none|72|0|-|0|0/0/0/0|-|-|-|-|0|
|local_a|6|weak|72|24|14|0|5/19/0/0|24/24/23/0/0/0/0|0/0/0/0/0/0/0|0/0/0/0/0/0/0|0/0/0/0/0/0/0|0|
|local_b|1|weak|72|24|14|0|10/14/0/0|24/24/23/0/0/0/0|0/0/0/0/0/0/0|0/0/0/0/0/0/0|0/0/0/0/0/0/0|0|
|local_b|2|none|72|0|-|0|0/0/0/0|-|-|-|-|0|
|local_b|3|weak|72|24|11|0|20/4/0/0|24/24/23/0/0/0/0|0/0/0/0/0/0/0|0/0/0/0/0/0/0|0/0/0/0/0/0/0|0|
|local_b|4|strict|64|24|14|0|1/23/0/0|24/24/23/0/0/0/0|0/0/2/0/0/0/0|0/0/1/0/0/0/0|0/0/0/0/0/0/0|0|
|local_b|5|none|72|0|-|0|0/0/0/0|-|-|-|-|0|
|local_b|6|none|72|0|-|0|0/0/0/0|-|-|-|-|0|
|probe_a|1|none|72|0|-|0|0/0/0/0|-|-|-|-|0|
|probe_a|2|weak|72|24|16|0|2/22/0/0|24/24/23/0/0/0/0/22/20|0/0/0/0/0/0/0/4/4|0/0/0/0/0/0/0/3/3|0/0/0/0/0/0/0/0/0|0|
|probe_a|3|none|72|0|-|0|0/0/0/0|-|-|-|-|0|
|probe_a|4|none|72|0|-|0|0/0/0/0|-|-|-|-|0|
|probe_a|5|none|72|0|-|0|0/0/0/0|-|-|-|-|0|
|probe_a|6|weak|72|24|16|0|6/18/0/0|24/24/23/0/0/0/0/18/22|0/0/0/0/0/0/0/0/0|0/0/0/0/0/0/0/0/0|0/0/0/0/0/0/0/0/0|0|
|probe_b|1|weak|72|24|11|0|14/10/0/0|24/24/23/0/0/0/0/10/15|0/0/0/0/0/0/0/0/0|0/0/0/0/0/0/0/0/0|0/0/0/0/0/0/0/0/0|0|
|probe_b|2|none|72|0|-|0|0/0/0/0|-|-|-|-|0|
|probe_b|3|none|72|0|-|0|0/0/0/0|-|-|-|-|0|
|probe_b|4|none|72|0|-|0|0/0/0/0|-|-|-|-|0|
|probe_b|5|none|72|0|-|0|0/0/0/0|-|-|-|-|0|
|probe_b|6|none|72|0|-|0|0/0/0/0|-|-|-|-|0|

## Resultado conjunto

De 36 reinicios, uno produjo una adquisición firme, 12 ofrecieron referencias provisionales y 23 quedaron sin selección. Las 312 oportunidades observadas corresponden a 13 sesiones de 24. Se efectuaron 1045 intentos de decodificación y hubo 16 aciertos de rama sobre 11 oportunidades distintas. En cinco oportunidades hubo alguna confirmación, en tres sesiones, y ninguna de las 13 terminó con confirmación. No hubo errores de ejecución declarados.

En probe hubo 72 oportunidades, todas provisionales. El pico actual obtuvo 4/50 lecturas válidas y la predicción 4/57. Ambas confirmaron tres veces frente a cero de CP, todas en la misma sesión. En las 42 oportunidades en las que ambas ramas ejecutaron, las dos acertaron cuatro veces. La mediana de la distancia al pico observado fue de 203 muestras con la posición nominal y de 5 con la proyección (13,22 y 0,33 µs). Si se incluyen dos proyecciones que quedaron fuera de la ventana, las medianas pasan a 206 y 5,5 muestras en 44 casos. El pico es una referencia interna y no una medida independiente del error real. La repetición probe_b obtuvo una selección provisional con 24 capturas sin aciertos y cinco reinicios sin selección.

La búsqueda localizada y la diagnóstica sumaron 216 oportunidades. En 71 faltó un pico elegible, en 144 no se superó SSS y solo en una se validó una referencia completa. Las ramas estrictas de proyección y de proyección con calibración tuvieron cero oportunidades. En ninguna sesión se llegó a las 18 lecturas necesarias. Los 12 autocontroles de arranque de probe verificaron en CPU la aritmética con datos sintéticos, incluidos el rechazo de 17, la aceptación de 18 y 24 estables, el rechazo de deriva, el cambio de trama y la compensación temporal. No se extrapolan esos resultados a la frecuencia física.

La hipótesis de que los picos permiten anticipar una ventana mejor situada tiene apoyo provisional. No hay evidencia de continuidad sostenida ni de que la proyección supere a usar el pico actual. Para atribuir el bloqueo de la referencia secundaria a una causa concreta falta distinguir entre una puntuación SSS insuficiente y el rechazo por proximidad del segundo candidato. La telemetría de etapa 2 agrupa ambos motivos y no contiene muestras para reconstruirlos. Faltan sesiones independientes con identidad verificada y dos referencias temporales válidas o más.

## Dictamen ABCD

Astra propuso las variantes, Sol revisó los planes y Luna implementó los tres ensayos. Sol D verificó de forma independiente las huellas y la relación de los binarios con sus ELF, las máscaras y la reconstrucción de las proyecciones. PASS de integridad y reproducción temporal. Mejora sostenida del MIB sin demostrar. Se restauró MicroCore, se verificó la imagen en flash y se comprobó la carga de sus nueve módulos. La huella de la salva GPS sigue intacta.
