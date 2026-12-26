# ANGLE · Proyección de las referencias y dispersión postecualización

[Análisis previo](ANGLE_HISTORY.md) · [Histórico de pilotos y símbolos](PILOT_CHANGES.md) · [Receptor de referencia](CONFIRMHOLD_RESULTS.md)

## Pregunta y alcance

Astra propone observar en la placa física si, además de la magnitud
T del producto de correlación, conservar su dirección mejora el orden
de las lecturas válidas y fallidas de SIB1. Se comparan las dos medidas
sobre los mismos símbolos con el canal B aplicado. El control técnico y
las pruebas de los lectores en el PC quedan fuera de los contrastes.
La observación de pilotos no entra en la elección de canal, el bucle de
seguimiento, la aceptación del mensaje ni el calendario de captura.

Se parte de CONFIRMHOLD, recibido de forma pasiva en el ESP32-S3.
Sin segunda decodificación, cambio de JOIN, de estimador, máscaras, CRC
o UPER. Se mantienen el GPS, sus salvas, MicroCore y las series
históricas. Solo información de difusión pública y resultados de medida.
No se registran muestras, mensajes, identificadores, ubicación, claves,
sesiones de red ni tráfico privado. No hay emisión ni registro celular.

## Indicadores

Para cada una de las seis correlaciones ya disponibles se conserva la
parte real P y la imaginaria Q del siguiente valor complejo Z, ambas
redondeadas con signo en unidades de 0,0001.

~~~text
Z = suma(conj(prediccion) * referencia) / (sqrt(energia_prediccion) * sqrt(energia_referencia))
~~~

El orden es 01A, 01B, 23A, 23B, 11A, 11B. La referencia 01 se observa
en s7 sobre los puertos 0 y 1, la 23 en los pilotos reservados de s8
para los puertos 2 y 3, y la 11 en s11 sobre los puertos 0 y 1.
En 23 la interpolación de B aprovecha otros tonos del mismo símbolo.
En 01 y 11 el canal B ya se renovó en s4. No se equiparan los
intervalos temporales ni se convierten estos ángulos en hercios.
P combina magnitud y dirección. El argumento con signo se obtiene
en el PC con atan2(Q,P). Informar ángulos no definidos si P y Q son
cero. P cero sigue siendo una medida en el contraste.

Se conservan las magnitudes T y el ángulo del canal original 01A de
Y1. Ningún recorte para hacer admisible una fila. Comprobar energía y
norma positivas y finitas, coordenadas finitas y conversión segura,
componentes enteras en [−10000,10000]. Para cada par exigir
|hypot(P,Q) − T| ≤ 1,25. Para 01A exigir además que la distancia
euclídea a (T cos(a), T sen(a)) no supere 1,25 + 0,00051 T,
donde a es el ángulo de Y1 en radianes. Los límites incluyen
0,5 + √2/2 de error máximo por redondeo de la magnitud y del vector,
la resolución de un milirradián de a y un margen numérico. Son
verificaciones de representación. Una inversión sistemática de la
parte imaginaria en otros pares podría conservar la norma. Por eso
el control previo debe comprobar signo y orden de los seis pares.

## Diseño previo de la comparación física

Una única ejecución de cada bloque. El control técnico anglecheck.json
usa dos reinicios 23 con inversión 00. Una vez admitido, dos bloques
nuevos angle_a.json y angle_b.json con cuatro reinicios 2323 e inversión
0000 cada uno. Mantener la misma imagen y comprobarla antes de cada
bloque. No sustituir reinicios y no condicionar el segundo bloque al
resultado del primero. No reutilizar control ni medidas de otras
series como observación nueva. Comparar ambas rondas contra la
historia de 96 y 104 filas incluidos los controles de SOLO y SOLOARENA.

Cada reinicio tiene 104 oportunidades, ocho para calibrar y 48 parejas
posteriores del brazo B. Primeras de fase 0 con RV0 seguidas de fase 4
con RV3 en modo 2, o de fase 2 con RV2 seguidas de fase 6 con RV1 en
modo 3. Cuatro sondeos y 104 inspecciones de cada subtrama.
Solo se abre la serie principal si se verifican íntegramente los dos
reinicios de control, todas las comprobaciones heredadas y del nuevo
observador y el calendario completo de 206 intervalos positivos de
dos pasos. El número de aciertos no interviene en la admisión.

Se mantienen las metas de CONFIRMHOLD por reinicio. Informar los
siete intervalos de calibración y el de entrada a B aparte. Exigir
95 de 95 intervalos internos de dos pasos con duración positiva de
hasta 9.600.000 ciclos a 240 MHz, sin tolerancia ni descuento.
Cada uno de los doce bloques fijos de ocho lecturas debe contener
al menos una aceptación. La racha máxima de fallos permitida es de
ocho, incluidos los extremos. Informar también las 89 ventanas móviles.
Separar integridad, calendario, cadencia, continuidad y evidencia de
calidad. No se reabren SOLOARENA ni ENDURANCE.

## Contraste principal

Solo las primeras oportunidades posteriores a la calibración con
asignación de confianza. Acierto si la decisión primaria estricta
acepta, fallo si la rechaza. Las ausencias se mantienen en los
denominadores de cobertura, sin asignarles valores de calidad. Dentro
de cada reinicio se separan fase, RV, bloque inicial de recursos,
longitud de asignación, K, CFI y paridad del ajuste s8. Se cruza cada
acierto con cada fallo del mismo estrato. Un acierto con valor mayor
que el del fallo recibe un punto, empate medio punto y menor cero.

La diferencia primaria es la media del puntaje de P11B menos el de
T11B. Igual peso a cada cruce dentro del estrato, a cada estrato
comparable dentro de su reinicio y a cada reinicio dentro de su
grupo. Informar estratos y reinicios sin contraste. Si algún reinicio
carece de contraste la repetibilidad queda sin evaluar. Con los ocho
comparables se requiere que la diferencia sea estrictamente positiva
en los dos bloques y en ambos modos de cada bloque, y en al menos
tres de cuatro reinicios por bloque. Se aplica el criterio a los
valores exactos y se informa todo desacuerdo. Los cruces de lecturas
comparten observaciones. No se tratan como muestras independientes.

## Diagnósticos secundarios

Repetir el cálculo con la dispersión D11 en dirección inversa y contar
cuántas veces P11B corrige o invierte el orden de T11B, incluidos los
cruces en que T11B y D11 discrepan. Separar empates. Comparar las
primeras lecturas aceptadas y fallidas, las segundas con y sin suma
y las parejas recuperadas y perdidas por reinicio. Mostrar medidas
de los seis conjuntos, P, magnitudes T, dispersión D, valor absoluto
del ángulo, signo o dirección circular, ceros y giro original. Informar
los cambios angulares B menos A con distancia circular.

Contrastar descriptivamente las tablas históricas de
[PILOT_CHANGES](PILOT_CHANGES.md) y [PILOT_PARITY](PILOT_PARITY.md)
conservando las diferencias de diseño. Desglosar las oportunidades
en que suben las tres T, empatan una o más o quedan las demás,
y las zonas con D mayor en B, de cero a tres o con algún empate.
Mantener la comparación de reinicios de igual modo dentro del bloque,
con 48/48 parejas aceptadas frente a al menos una pareja perdida.
La fase de captura, su RV, la posición y la paridad del piloto
están relacionadas. No inferir causalidad, corrección del reloj
ni mejora de conectividad a partir de un indicador.

## Registro, memoria y controles exigidos

La fila de cálculo original de 13 enteros sigue intacta. Guardar
cada fila como 13 enteros con signo de 16 bits comprobados antes de
estrechar. Usar una fila de trabajo de 52 bytes en anchor_sweep, 104
filas de 26 bytes y 96 filas nuevas de 26 bytes, con capacidad y
alineación verificadas. Tamaño calculado del conjunto 7.968 de
8.192 bytes. Sin uso extra de g_x0 ni de memoria persistente. Limpiar
cada fila de cálculo antes y después de la inspección y devolver los
punteros a nulo. No conservar una observación parcial como válida.
Si una magnitud original se desborda, incluso durante la calibración,
vetar el transporte sin cambiar angle e invalid usados por FOLLOW.

La instrumentación solo se activa después de calibrar. Un error del
observador invalida el ensayo y conserva intacta la decisión primaria.
Las seis observaciones se obtienen una vez cada una. Cada asignación
detectada debe tenerlas todas, incluso cuando se rechace después.
Sin asignación no debe haber ninguna medida, el estado y los valores
deben ser cero. No inferir la disponibilidad a partir del CRC.

Después del barrido se emiten 48 paquetes AG1 por ronda de dos rondas,
cierre AG1END y el Y1 íntegro original. Cada registro AG1 ocupa
60 bytes en orden little endian, formato <BBBBI24hI. Bytes 0 a 3
para versión 1 o 129 según ronda, pareja j de 0 a 47, modo 2 o 3 y
estado de las dos posiciones. Dos bits por posición, la primera en
los bits 0 y 1 y la segunda en 2 y 3. Estado 0 ausente, 1 completo,
2 error, 3 reservado. Cuatro bits altos a cero. Después se incluye
el CRC32 encadenado en orden ronda y posición de los cuatro cuerpos
Y1 de 101 bytes asociados a PH8+2j y PH9+2j, excluyendo el propio
CRC de Y1. Luego los doce enteros de la primera posición y los doce
de la segunda en orden P y Q por correlación. Cierra el CRC32 de los
56 bytes previos. Exigir ambas rondas idénticas salvo versión y CRC
exterior, codificación canónica, orden, cierres y ausencia de
paquetes incompatibles o adicionales. Una cesión de tick por línea
solo en el informe posterior. No exportar datos primarios nuevos.

Antes de la placa probar con los fragmentos C de medida y transferencia,
incluyendo cuadrantes, signo, orden, ceros, entradas no finitas, límites,
errores, ausencia, duplicados, enlaces y estados. Probar los lectores
con y sin optimización de Python y contrastar los resultados del cálculo
de concordancia con un control independiente. Prohibido contar pruebas
de software como recepción. Comprobar las fuentes de la imagen, el
modo pasivo, sus secciones y su huella antes del control físico.

Sol B aprobó el diseño con el ajuste de memoria y la separación
estricta del observador. Se exigen los 13 históricos desde spancheck
hasta soloarenacheck con 50 barridos de 96 y ocho de 104, incluidos
los fallidos. Reservar todas las rondas disponibles y los 58 prefijos
de 96 distintos, también para controlar reutilización entre los
bloques nuevos. En las nuevas sesiones exigir las validaciones de
CONFIRMHOLD y la decisión primaria de SOLO sin su segunda decodificación.
El cierre AG1END lleva el recuento 48 de parejas y errores 0.
Nombre de sección angle en cada sesión con packets, count y err.
El contenido de Y1 y su cierre mantienen su formato anterior.
