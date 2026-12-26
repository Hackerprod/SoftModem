# Calidad de pilotos y dispersión después de ecualizar

[Protocolo previo](QUALITY_PROTOCOL.md) · Exploración (`quality.json`, archivo local) · Confirmación (`quality_check.json`, archivo local)

Se midió en el ESP32-S3 con dos series de ocho reinicios sobre difusión
pública. Misma imagen, antena y programa. Las condiciones de propagación
no se controlaron. Las cifras de calidad son adimensionales, redondeadas
a 0,0001. Solo se conservan medidas agregadas por intento. Los mensajes
son lecturas, no información necesariamente distinta.

## Qué separó las sesiones

| Grupo | Sesiones | D0 | D1 | F01 | F23 | T01 | Giro absoluto en radianes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Al menos una lectura | 13 | 0,4041 | 0,4014 | 0,3985 | 0,5360 | 0,4192 | 0,706 |
| Sin lecturas | 3 | 0,4095 | 0,4093 | 0,4015 | 0,5126 | 0,4108 | 1,690 |

Mediana de las medianas por sesión. D0 y D1 miden dispersión de las
magnitudes de los componentes QPSK tras ecualización en las mitades
inicial y final. Un valor pequeño puede ocultar decisiones de cuadrante
incorrectas. No hay una constelación ideal conocida para medir EVM
absoluta de los datos. F01 y F23 miden coherencia entre pilotos vecinos
de cada grupo de puertos. T01 compara los símbolos 0 y 7 en las mismas
subportadoras de la asignación para los puertos 0 y 1. El giro absoluto
es el valor absoluto del argumento de esa suma compleja. Ninguna de
estas medidas distingue por sí sola entre ruido, interferencia y error
de reloj.

| Reinicio | Mensajes /96, serie 1 | Giro mediano absoluto | Mensajes /96, serie 2 | Giro mediano absoluto |
|---|---:|---:|---:|---:|
|1|13|0,708|65|0,210|
|2|8|1,067|1|0,808|
|3|1|1,101|28|0,706|
|4|35|0,529|15|0,742|
|5|37|0,667|0|1,842|
|6|61|0,234|4|0,812|
|7|0|1,029|42|0,315|
|8|0|1,690|23|0,559|

La asociación exploratoria de Kendall entre giro absoluto y cantidad
de lecturas fue −0,831 en los 16 reinicios. La dispersión inicial dio
−0,509 y la final −0,441. El giro no formaba parte de las cinco reglas
primarias. Es una pista para un ensayo nuevo, sin umbral aprendido.

## Comparación dentro de las sesiones

| Serie | Capturas | Asignaciones utilizables | Éxitos de primera lectura | Éxitos tras suma | Éxitos de segunda sin suma | Total |
|---|---:|---:|---:|---:|---:|---:|
| Exploración | 768 | 744 | 39/375 | 97/322 | 19/47 | 155 |
| Confirmación | 768 | 728 | 40/364 | 116/307 | 22/57 | 178 |

Las columnas de éxitos usan asignaciones reales, con 384 primeras y
384 segundas oportunidades previstas por serie. La combinación depende del
resultado previo. No se pueden comparar sus tasas como brazos aleatorios.
En ambas series hubo 744 intervalos internos de dos pasos, 16 transiciones
planificadas, cero vetos SF6 y cero medidas inválidas en las asignaciones.

Solo cuatro reinicios de cada serie tuvieron primeras lecturas tanto
válidas como fallidas en un mismo estrato. Se compararon 39 aciertos y 128
fallos en la primera, 40 aciertos y 144 fallos en la segunda. En esas
observaciones la mediana de D0 fue 0,3674 frente a 0,4043 y 0,3840 frente
a 0,4015 respectivamente. F01 cambió de dirección entre las series.

| AUC estratificada ≥0,60 | D0 | D1 | F01 | F23 | T01 |
|---|---:|---:|---:|---:|---:|
| Exploración, sobre 8 |4|3|3|3|1|
| Confirmación, sobre 8 |4|2|2|4|1|

Ningún indicador alcanzó los cinco reinicios requeridos en ambas
series. Los reinicios sin contraste se conservan. La dispersión inicial
sí superó el umbral en los ocho reinicios comparables. No se selecciona
un filtro de descarte.

## Revisión

~~~text
python -B quality_host.py quality.json
python -B quality_host.py quality_check.json
python -B quality_metrics.py quality.json quality_check.json
python -B quality_sessions.py quality.json quality_check.json
~~~

La imagen de diagnóstico reutiliza las FFT existentes. El cálculo se
realiza antes de combinar lecturas. El procesador no emite mensajes
de depuración hasta completar el barrido. Se comprobó la configuración
RX_ONLY y la ausencia de rutas de transmisión intencionada de la
aplicación, sin instrumentación metrológica de RF. No hubo alta ni
sesión de datos en Monogoto.

## Recuento por reinicio verificado por Sol D

Se indican los aciertos y fallos con contraste, estratos, pares
comparables y probabilidad de ordenar un acierto por encima de un fallo.
Los ocho reinicios sin ambos desenlaces carecen de AUC.

| Serie y reinicio | Aciertos / fallos | Estratos | Pares | D0 | D1 | F01 | F23 | T01 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|1.1|1 / 22|1|22|0,636|0,409|0,955|1,000|0,409|
|1.4|6 / 42|2|124|0,758|0,786|0,734|0,508|0,718|
|1.5|8 / 40|2|158|0,918|0,886|0,570|0,753|0,582|
|1.6|24 / 24|2|286|0,811|0,769|0,668|0,650|0,521|
|2.1|26 / 21|2|273|0,678|0,641|0,414|0,810|0,504|
|2.3|2 / 44|2|44|0,841|0,591|0,523|0,659|0,795|
|2.7|10 / 34|2|170|0,694|0,665|0,641|0,694|0,579|
|2.8|2 / 45|2|45|0,667|0,422|0,644|0,622|0,267|

Cada asignación aportó 768 y 864 componentes, respectivamente. Hubo 22
pares de pilotos por grupo para F y 24 para T. Las 1.472 mediciones
compartían geometría de recursos. La asociación del ángulo dentro de
cada serie fue −0,764 y −0,857. El recálculo independiente usa los
contadores de la placa, sin muestras IQ para repetir toda la señal.
