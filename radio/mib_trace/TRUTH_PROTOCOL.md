# TRUTH · Signos de las componentes sistemáticas y calidad de recepción

Propuesta de Astra, revisión de Sol. El resultado buscado es la
discrepancia de los signos de la primera lectura con la palabra
pública de SIB1 finalmente validada por el propio receptor. Es una
comparación condicionada a disponer de esa palabra. El decodificador
utiliza la primera señal tanto en directas como en rescatadas. No hay
verdad independiente del emisor ni una medida de BER del enlace.
El valor de una lectura que no produjo referencia se deja ausente.

## Diseño anterior a la medición

Ocho reinicios físicos únicos en ESP32-S3. Orden 23232323, inversión
00111100, 8 posiciones iniciales y 44 parejas de 2 por reinicio, 22
para cada método de [SCRATCH](SCRATCH_PROTOCOL.md). Mantener la misma
ruta de recepción, estimación, ecualización, suma, decodificación y
controles. Sin selección ni promoción a continuidad. Solo difusión
pública, sin emisión, conexión, autenticación ni credenciales. No
registrar símbolos, decisiones de bits, identificadores ni mensajes.
Los casos internos del dispositivo sirven solo de autoprueba.

La referencia es la primera oportunidad válida por pareja. La primera
es fiable si el horario real, la fase, la versión de redundancia y el
control de asignación original pasan sin exigir resultado favorable
del CRC. La confianza de la asignación usa las máscaras originales,
incluida la negativa. El análisis conserva los siguientes casos.

- Directa si la primera oportunidad fue aceptada estrictamente.
- Rescatada si la primera fiable careció de CRC positivo y se aceptó
  estrictamente la segunda con suma efectiva, la misma longitud K
  y las comprobaciones originales del período común de ocho tramas.
- Primera fiable sin referencia si no se cumple ninguno de los dos.
- Sin asignación de confianza o sin registro verificable, por separado.

No usar la segunda sola como referencia. No sobrescribir una directa.
En [TS 36.331 §5.2.1.2](https://www.etsi.org/deliver/etsi_TS/136300_136399/136331/10.17.00_60/ts_136331v101700p.pdf#page=26)
se describe la periodicidad de SIB1. Las dos observaciones de la pareja
están separadas por cuatro tramas dentro del mismo período en el caso
rescatado. Se mantiene la comprobación de tiempo original sin inferir
una recepción cuando no existió.

## Medición en la placa

En los N = K − 24 bits de carga útil se compara el signo de
`join_soft[3*i]` del primer bloque con el bit i, primero el de mayor
peso de cada byte, de la carga validada. K debe coincidir con
8 · (longitud en bytes + 3). Se excluyen el CRC y la terminación del
código. La señal es la salida de la cuantización y de la recuperación
de tasa antes de combinar dos oportunidades. No se vuelve a ejecutar
la decodificación. Los índices sistemáticos y la convención de signo
se verificaron en la implementación local de la ruta de recepción,
`dl_rar.c` y `turbodecoder_gen.c` (extracción y decisión en bytes).
Se sigue la organización de [TS 36.212 §§5.1.3.2 y 5.1.4.1](https://www.etsi.org/deliver/etsi_ts/136200_136299/136212/14.13.00_60/ts_136212v141300p.pdf#page=14).

Positivo representa uno. Conservar por pareja tres enteros sin signo
de 16 bits, err es el número de signos no nulos incorrectos, zero el
número de ceros, rot el número de signos no nulos que discrepan del bit
(i+1) módulo N. Los tres valen 65535 exclusivamente cuando falta
referencia. El total de aciertos es N − zero − err. La tasa e vale
err/(N − zero) cuando existe algún signo y es N/D en otro caso.
Informar también zero/N. Los ceros pueden incluir cancelaciones,
cuantización o posiciones sin información. La dispersión previa
a la cuantización se sigue midiendo en la ruta existente.

## Contraste fijado

B es el método principal y A es descriptivo. La unidad es la primera
observación y se conserva su propia asignación. Estratificar por
reinicio, método, fase, versión de redundancia, bloque inicial,
ancho, K y CFI de la primera lectura. Dentro de cada estrato con
ambos desenlaces calcular la media de e de las rescatadas menos la
media de e de las directas. Dar el mismo peso a cada estrato mixto,
después a cada sesión. Para considerar consistente una mayor
discrepancia en las rescatadas de B se exigen integridad y orientación
válidas, 8/8 sesiones comparables, media estrictamente positiva y
al menos siete de ocho diferencias positivas. Empate no favorece
la hipótesis. Si alguna sesión no admite el contraste queda N/D la
media de ocho y se muestran las disponibles sin sustituir sesiones.

En los cruces rescatada contra directa del estrato, distinguir si
el menor e coincide con T11 mayor o D11 menor, con ambos, o con
ninguno. Si e, T o D empatan, contar el cruce como empate. El balance
es (solo D − solo T) dividido entre todos los cruces incluidos empates.
Ponderar por igual estratos y después sesiones. T23 y D1, T01 y D0 son
contrastes secundarios. Los cruces comparten lecturas. Quedan aparte
los fallos que el decodificador nunca resolvió.

## Integridad y transporte

En g_x0 usar solo el espacio que queda tras JOIN y LATE, 296 bytes.
Los 44 triples consumen 264 bytes. Se inicializan ausentes y se
descartan al final. Verificar alineación, espacio y vida. Comprobar
orden, polaridad, ceros y rotación con un patrón local asimétrico que
cruce límites de byte y el extremo, con paridades distractoras. Esa
autoprueba va fuera de las capturas. Exigir además en las directas
agregadas con signo al menos una referencia y menos errores que al
invertirlos y que al girar la referencia un bit. Informar por fase
y sesión. Una discrepancia de orientación bloquea la interpretación.

Solo tras terminar el barrido, antes de la primera Y1, escribir dos
rondas consecutivas de 11 líneas `TR1 <base64>` y el cierre siguiente.
Cada línea usa Base64 canónico de 40 caracteres para 30 bytes. Estructura
little endian `<BB12HI` con versión 1 en la primera ronda y 129 en la
segunda, índice de grupo 0 a 10, cuatro triples err,zero,rot consecutivos
en orden de pareja y CRC32 IEEE de los primeros 26 bytes. El primer
triple corresponde a los índices 8 y 9 del barrido. Un tick de cesión
por grupo y entre grupos de cuatro Y1, fuera de las capturas. Si no hubo
barrido, ninguna línea TR1 y cierre con count cero.

~~~text
TR1END count=N err=N calls=N cycles=N peak=N self=N
~~~

count es el número de parejas (44 o 0). err debe ser cero, calls cuenta
mediciones efectivas de signos, cycles suma sus ciclos, peak es el
máximo y self debe ser uno por autoprueba satisfactoria. Los costes se
evalúan también por los intervalos efectivos. En JSON `truth` guarda
`packets` (lista de 22 cadenas canónicas sin prefijo), los seis enteros
del cierre y `pairs` (lista de 44 listas de 3 enteros, índices implícitos).
No se guardan líneas dañadas. Se mantiene el observador de BALANCE y las
dos rondas Y1. Misma validación de [BALANCE](BALANCE_PROTOCOL.md) salvo
que la imagen debe coincidir con truth.bin. Para declarar integridad,
exigir 176 TR1 íntegras en orden, contenido idéntico en ambas rondas
excepto versión y CRC, 1.536 Y1, 768 inspecciones de cada subtrama, 32
sondeos con los mismos vetos y 760 intervalos positivos de dos pasos.
Verificar aparte el objetivo exacto de 40 ms, informar excesos por
ciclos sin redondear. Sin sustituir rondas ni aceptar omisiones.
