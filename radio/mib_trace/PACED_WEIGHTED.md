# PACED · Qué parte de la dispersión permanece al considerar la potencia

[Análisis exploratorio de las señales del protocolo PACED](PACED_PROTOCOL.md) · [Definiciones de GAIN](GAIN_PROTOCOL.md)

Este contraste auxiliar de las mismas mediciones se fija antes de
examinar las nuevas señales. No interviene en la elección de un peso,
las condiciones de éxito o la adquisición. No se cambia el firmware
ni se requiere otra observación. Se excluyen todos los controles.

## Motivación

Dos lecturas pueden tener igual dispersión de magnitudes en los tres
últimos símbolos de SIB1. Si en una las desviaciones se concentran
en componentes de baja potencia de canal estimada, esas discrepancias
reciben menos peso al decodificar con W. Se contrasta si una medida de
dispersión que tenga en cuenta el peso distingue los aciertos de W de
sus fallos mejor que la dispersión del mismo tramo por sí sola.

Sea X el valor absoluto de una componente ecualizada en s11 a s13,
μ su media sin peso, D la dispersión D11 y w la potencia estimada por
pareja dividida por su media de la época. La cola tiene la misma
media de potencia que esa época por repetición de la geometría. La
medida R se define en GAIN. Antes de los redondeos se cumple

~~~text
D = media((X − μ)²) / media(X²)
1 − D = μ² / media(X²)
R = media(w (X − μ)²) / media((X − μ)²)
Q = R D / (1 − D) = media(w (X/μ − 1)²)
~~~

Q es el error cuadrático relativo de las magnitudes respecto a su
media original, ponderando el error por w. No es la dispersión de
las entradas wX al turbo, la varianza respecto a una media ponderada,
ni la EVM respecto a símbolos transmitidos conocidos. No informa de
errores de signo. Entradas iguales pueden recibir decisiones distintas
según las otras dos zonas, la geometría del código y el ruido.

## Comprobación

Solo utilizar las dobles decisiones fiables del bloque principal.
Calcular Q con la D11 grabada en diezmilésimas y el R binario de T1.
Si R no está definida o D11 es 10.000 excluir Q y contar la ausencia
por separado. Formar todas las parejas con distinta decisión de W en
el mismo reinicio, fase, RV, paridad, geometría, K, CFI y orden.
En las mismas parejas contrastar D11 y Q menores, T11 mayor y L menor
en el acierto. Repetir separadamente para U y, como descripción de
las recuperaciones, entre 01 y 00. Dar medio punto por empate. Promediar
primero en el estrato, después en la sesión y al final entre sesiones
comparables. Contar en cuántos reinicios Q ordena mejor, igual o peor
que D11. Si la dirección cambia o no es repetible, conservar el dato.

Para mostrar sensibilidad al redondeo de D11 calcular también el
intervalo de Q con D11 ± 0,5 unidades del registro, respetando los
extremos y conservando R. Contar los cruces en los que se solapan los
intervalos. Esto solo comprueba ese redondeo, sin estimar el error
aritmético de las acumulaciones de coma flotante. Son comparaciones
descriptivas entre posiciones reutilizadas del mismo barrido.

Como control de similitud, en cada estrato anterior ordenar por D11
ascendente y PH ascendente, emparejar vecinos sin reposición, descartar
solo el último si hace falta y repetir invirtiendo todo el orden antes
de emparejar. Para las parejas con distinto resultado de W medir las
distancias mediana y máxima de D11, la dirección de Q, D11 y T11 y
la proporción de pares donde D11 y Q se contradicen. Repetir para U.
Incluir empates explícitos. Los dos órdenes comparten observaciones y
se publican separados. No elegir una tolerancia después de ver los
resultados ni atribuir igualdad del resto de la señal a esta cercanía.
