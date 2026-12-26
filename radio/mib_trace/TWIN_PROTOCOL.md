# TWIN · Dos decisiones sobre los mismos símbolos ecualizados

[Sesgo de la comparación intercalada](GAIN_RESULTS.md) · [Definiciones de calidad y potencias](GAIN_PROTOCOL.md) · [Reserva temporal del turbo](SOLOARENA_RESULTS.md)

## Pregunta

En GAIN las cinco primeras lecturas en las que solo ganó W en los
grupos vecinos ya tenían menor dispersión en la entrada que recibió
W. Con la misma captura y la misma asignación, ¿cuántas veces cambia
la decisión al ponderar cada componente por la potencia relativa
de su pareja de recursos? ¿Qué calidad presentan las referencias y
qué dispersión presentan los símbolos en los casos de acuerdo y
en los de desacuerdo?

Ensayo en el ESP32-S3 de difusión pública de SIB1. Solo recepción,
sin credenciales de telefonía, emisión, tráfico privado, datos de
localización ni identificadores de red. No se conservan muestras,
símbolos, palabras de datos ni decisiones de bit. No se modifican
MicroCore ni la salva de GPS.

Se mantienen los resultados negativos y los requisitos de GAIN,
SOLOARENA, CONFIRMHOLD y ENDURANCE. TWIN es un instrumento de
comparación por lectura individual. Las posiciones de diagnóstico
se programan más separadas para completar ambas decisiones sobre
la misma entrada. Se reportan las oportunidades no observadas en
esa cuadrícula temporal. Esta prueba no valida continuidad a 40 ms,
selección para producción, transmisión ni registro de la SoftSIM.

## Diseño de lecturas y orden

Los dos reinicios de control técnico están separados de cualquier
dato posterior. Cada reinicio tiene ocho posiciones de calibración,
separadas por dos pasos en la cuadrícula observada. Tras calibrar se
prevén 96 lecturas individuales alternando las dos fases del modo.
Las siguientes 96 transiciones, incluida la entrada a diagnóstico,
tienen seis pasos de 20 ms cada una. En modo 2 las fases son 0 y 4
con RV0 y RV3. En modo 3 son 2 y 6 con RV2 y RV1. No se agrupan como
parejas de mensajes recuperados. JOIN opera solo durante calibración.
Fuera de ella, mix y used deben valer cero. La corrección del seguimiento
se sigue obteniendo de sus pilotos originales.

Para PH i ≥ 8, t = i − 8, j = floor(t / 2) y h = t módulo 2. La vía W va
primero si (j módulo 4 pertenece a {1, 2}) XOR inv XOR h vale uno.
En las demás va primero U. La paridad de ajuste de s8 se mantiene
como en GAIN. Con j múltiplo de seis se reserva una identidad de
U contra U o W contra W según la vía primaria. En el resto, la
segunda decisión aplica el otro peso. Así se obtienen 16 controles
de identidad y 80 comparaciones potenciales por reinicio. Hay dos
identidades y diez comparaciones por cada combinación de orden,
fase y paridad s8. Se mantiene toda posición aunque falte asignación.
Ninguna identidad se convierte en un voto de calidad de U contra W.

## Memoria y cálculo

Se usan los mismos pilotos y la misma ecualización de GAIN en ambos
recorridos. Solo cambia el peso entregado al cuantizador en cada uno.
Mantener las dos mediciones de ceros y recortes antes de decidir,
incluso en los controles de identidad. El registro GAP sigue siendo
exclusivo del primer decodificador. La segunda decisión debe dejar
intactos los contadores, estados de validación, seguimiento y máscaras.

En g_x1 se conservan las 96 mediciones de 28 bytes, la calibración
y el resto de la reserva de GAIN con 8176 de 8192 bytes. En g_x0 se
reservan 3168 enteros de 16 bits para el segundo búfer circular,
suficientes para 3 × 32 × ceil((1024 + 4) / 32). Durante la calibración
se usa para la suma habitual. Tras ella se usan sus 6336 bytes solo
para el diagnóstico transitorio. Las filas LATE se guardan solo para
las posiciones medidas (96 × 18 = 1728 bytes). Al leer la calibración
para Y1 se representa LATE con una estructura constante de ceros
porque en esa etapa no se calcula LATE. Comprobar el índice antes de
restar 8. No usar un puntero anterior al inicio del búfer.

Quedan 128 bytes al final de g_x0. Utilizar uno por posición medida
para el estado de sus dos decisiones, ocho para los resultados de
calibración y doce para indicar igualdad de los vectores de entrada
al turbo, un bit por posición medida. Reservar doce bytes sin usar.
Verificar dimensiones y alineación en compilación. No añadir un
segundo arreglo de muestras ni reducir la capacidad para K.

Para cada asignación medida se recorre una sola vez la rejilla y se
utilizan las mismas componentes y la misma secuencia. Acumular en
dos búferes circulares independientes, con el mismo jp, centinela,
índices ficticios y fin de recorrido. En identidad suministrar a
los dos búferes el valor correspondiente al mismo peso y comprobar
de forma exacta sus entradas desentrelazadas, antes de que el turbo
pueda modificarlas. En comparación suministrar U y W en el orden
previsto. Reutilizar demi al desentrelazar tras copiar la primera
entrada a su espacio final y guardar la segunda en el espacio de su
búfer circular. No duplicar un vector ya acumulado para simular la
identidad. Comprobar los márgenes y la cola de ceros del turbo.

La segunda revisión se ejecuta solo sobre la asignación pública
válida y con resultado técnico completo de la primera. Aislar las
estructuras y guardar y restablecer el estado en cada salida, según
SOLOARENA. La zona del decodificador debe ser de la misma clase en
las dos pasadas. Descartar las entradas, salidas y memoria temporal
en todos los caminos. Solo se informan números y banderas.

## Auditoría del transporte

Mantener los indicadores de calidad Y1 con ambas rondas y su cierre.
Emitir antes T1 con dos rondas de 48 paquetes de 72 bytes. Versiones
2 y 130. Líneas con T1, espacio y 96 caracteres base64 canónicos.
Cierre T1END count=48 err=0. Cada sesión incluye twin con packets,
count y err. Los dos cuerpos deben ser idénticos salvo versión y CRC.
Los números siguen el orden little-endian.

* Bytes 0 a 7. Versión, j, modo, inv y enlace CRC32 como en G1,
  calculado sobre los cuerpos de cuatro Y1, añadiendo ambas copias
  de la calibración PH floor(j/2) al final si j < 16.
* Bytes 8 a 63. Las dos filas de G1 con el mismo formato <7Hh3f y
  mismos significados de los bits 0 a 8, aplicando el plan TWIN por
  posición. Los bits superiores desde el 9 al 15 registran en orden
  prefijo válido primario, prefijo válido secundario, UPER válido
  secundario, uso común de la arena temporal, comparación de bytes
  realizada, igualdad de bytes y control de identidad ejecutado.
* Byte 64. Recorte de calibración como en G1 (bajo y alto para cada
  índice de calibración por orden, cero a partir de j = 16).
* Bytes 65 y 66. Un octeto por posición con estado primario en el
  nibble bajo y secundario en el alto. 1 a 8 indica iteración que
  supera CRC, 9 indica agotamiento sin CRC, 0 ausencia. Los otros
  valores son inválidos y nunca cuentan como fallos de radio.
* Byte 67. Nibble bajo con estado de calibración de PH j/2 solo en
  j par inferior a 16, en el resto cero. Bit 4 para entrada idéntica
  al turbo en la primera posición, bit 5 en la segunda. Bits 6 y 7
  siempre cero. Sin asignación exigir entrada idéntica desmarcada,
  estados a cero y solo el bit del plan en la fila correspondiente.
* Bytes 68 a 71. CRC32 del paquete hasta el byte 67 inclusive.

Comprobar por filas y por sesión las cantidades de iteraciones
primarias, agotamientos, recortes y ceros frente a GAP incluyendo
calibración, así como toda la representación y las cotas de GAIN.
En una identidad o con entradas de turbo iguales exigir también
igualdad de K/8 bytes, iteración de éxito o agotamiento, CRC,
prefijo y UPER. En una comparación con ambas decisiones CRC positivas
verificar siempre los K/8 bytes, incluidos los del CRC. El resto
carece de comparación de salida. Una aceptación doble con bytes
distintos, errores de identidad o desacuerdo con la validación
estricta invalidan el reinicio. Conservar evidencia técnica sin
convertir un error de instrumento en dos decisiones negativas.

## Calendario e integridad

Control técnico twincheck.json, modos 23 e inversión 00, fuera de todo
contraste principal. Solo si pasa íntegro, dos bloques principales
twin_a.json y twin_b.json, modos 2323 en ambos, inversión 0011 y 1100
respectivamente. Verificar la misma imagen en los tres casos. Abrir B
independientemente del resultado de A. Un intento por reinicio, ninguna
reposición. Rechazar duplicados de los 70 prefijos de 96 y 20 barridos
de 104 ya disponibles desde spancheck hasta gaincheck, incluidos los
vetados, y entre los archivos nuevos. Comprobar ambas rondas.

Exigir en cada reinicio 104 inspecciones de cada subtrama, 208 Y1 y
96 T1 íntegros, cuatro sondeos con los criterios vigentes de GAIN y
sin fallos del receptor ni del instrumento. Exigir al menos una de las
dos identidades y al menos una de las diez comparaciones verificables
de cada combinación de orden, fase y paridad. No filtrar por número de
aciertos. Cumplir el programa de siete transiciones de dos pasos y
96 de seis, 590 pasos y 487 saltos de la cuadrícula elemental de
20 ms. Todos los intervalos reales deben ser positivos. Validar por
separado paso, medidas de tiempo, calibración, entrada e interior.
Comprobar los contadores DUAL y GRID sin reinterpretar sus campos
relativos a 40 ms. El tramo PH8 a PH103 dura nominalmente 11,4 s
con 96 muestras de las 286 oportunidades de 40 ms en ese tramo.

Para cada intervalo reconstruir G = dt + offset_actual − offset_anterior.
Requerir que el entero más cercano a G / (20000 × MHz) sea su número
de pasos, sin empate, con MHz = 240. En el calendario correcto G es
una diferencia entre dos instantes de la misma cuadrícula, redondeados
individualmente a ciclos. Para cada intervalo contiguo o acumulado de
G total y s pasos, exigir que los intervalos abiertos ((G−1)/s, (G+1)/s)
tengan intersección no vacía sobre todas las parejas de instantes
dentro del reinicio. Usar cocientes exactos o productos cruzados.
Así no se imputa el redondeo de los instantes a una variación del
período. No adaptar el calendario a una fila tardía.

## Qué se informa

Solo entre comparaciones técnicamente válidas clasificar en el orden
U y W. 11 significa aceptación estricta en ambas, 10 solo U, 01 solo W
y 00 ninguna. Exigir máscara de control, CRC, prefijo, UPER y ausencia
de vetos. Las 16 identidades por reinicio se mantienen separadas de
las 80 comparaciones previstas. Informar ausencia de asignación,
error técnico y veto por separado. Con ocho reinicios son 640
comparaciones previstas y 128 identidades. Publicar las cuatro clases
por reinicio, bloque, modo, fase y orden, tasas sobre lo previsto y
lo comparable, recuperación 01/(00+01) y pérdida 10/(11+10), sin
estimar cocientes con denominador vacío.

El saldo es 01 menos 10. Exigir para una dirección descriptiva
repetida saldo estrictamente del mismo signo en cinco de los ocho
reinicios como mínimo, en ambos bloques, ambos modos, los cuatro
cruces bloque por modo, los dos órdenes y las cuatro fases agregadas.
Si falta cobertura o integridad el contraste principal queda sin
evaluar. En caso de cobertura completa sin cumplir esas condiciones,
declarar dirección inconsistente. Informar por separado si además
la magnitud absoluta alcanza el equivalente de 20/192, al menos
67/640. Las lecturas próximas son dependientes. No inferir con un
conteo de posiciones independientes ni autorizar una versión por este
resultado.

Por sesión, fase y clase informar T01, T23, T11 y P11B, dispersiones
D0, D1, D11 y L, C, R, potencia final/inicial, ceros y recortes de
ambos métodos en las mismas filas. Resumir además por sesión y brazo
los éxitos y fallos verificables. Como comparación secundaria usar
el mismo procedimiento de GAIN por reinicio, fase, RV, geometría,
K, CFI, paridad y orden de decodificación. Para aciertos y fallos de
cada método, puntuación favorable a T, P11B, C y R mayores y D y L
menores en el acierto. Para los casos exclusivamente recuperados
por W frente a exclusivamente recuperados por U, informar las
direcciones explícitas y los empates. Sin observaciones de ambas
clases en un estrato, ese contraste no está definido. La potencia
y la dispersión comunes se miden antes de ponderar. No son producto
de la elección del primer método.


## Salvaguardas de cálculo y comprobaciones previas

Antes de acumular los valores de cada asignación de difusión de esta
prueba, incluida la calibración, verificar K y E y exigir
ceil(E / (3 × (K + 4))) × 127 < 10000. Es una cota superior del valor
absoluto en cada posición de ambos acumuladores. Cada vuelta completa
recorre exactamente las 3 × (K + 4) posiciones no ficticias y se suma
una componente limitada a 127 en cada una. Evita confundir un valor
real con el centinela 10000 y asegura que cabe en int16. Verificar
también la capacidad para Ncb, el recuento de componentes y la
longitud de los dos vectores. Un incumplimiento es un error técnico.

Fijar tras PH0 el índice absoluto de PH i en pasos de la cuadrícula
inicial más 2 × min(i, 7) + 6 × max(i − 7, 0). Una llegada tardía no
mueve el origen del resto de la serie. No capturar en el pasado. Si el
instrumento requiere ir al siguiente instante físicamente realizable,
marcar la desviación, usar el paso real y vetar el reinicio. No cambiar
una etiqueta de fase para aceptar un dato.

Usar 64 bits para el tiempo total, incluidos los 2832000000 ciclos
nominales a 240 MHz. En los 1180 intervalos de trama pueden cruzarse
una o dos vueltas de SFN. Conservar las comprobaciones HYP vigentes
para el cambio de época sin exigir datos idénticos entre tramas.
Comprobar la fase de cada posición, incluso sin asignación, y RV
ausente (−1) cuando falta. Mantener todos los controles de JOIN,
cambiando únicamente el predicado del plan de mezcla en el contexto
local de TWIN, sin editar ni simular los campos Y1. Restaurar todos
los lectores compartidos incluso tras rechazos.

En la comparación secundaria directa 01 frente a 10 se puntúa a
favor de 01 si R y C son menores, D y L mayores y los valores de T
y P11B menores. Esta orientación solo describe si los casos que W
recupera tienen más señal de dispersión y menor concordancia de
pilotos que los que pierde. No es una regla de selección. La razón
de potencias se informa sin suponer signo favorable.

## Pruebas anteriores a la medición

Usar una referencia independiente para cada RV y los K soportados,
comprobando los dos recorridos de cuantización y dematch, límites,
cola, índices ficticios, centinela y entradas no finitas de ambas
rutas antes de convertirlas. Comprobar fallos de reserva, restauración,
limpieza en las salidas, identidad aun con CRC fallido, controles
de máscara, JOIN y rechazo del cambio de tipo de reserva. Probar
las dos rondas y sus enlaces, alteraciones con CRC exterior nuevo,
calendarios, discrepancias del giro SFN, órdenes y paridades, el
límite de cinco de ocho y el de 66 frente a 67, con Python normal
y optimizado. Comprobar los símbolos, las secciones y la huella de
la aplicación de recepción antes de usarla. Los controles del PC
no se incluyen en las mediciones físicas.

Astra propuso la comparación y Sol B aprobó el diseño condicionado a
estos controles. El criterio de 40 ms no se modifica.
