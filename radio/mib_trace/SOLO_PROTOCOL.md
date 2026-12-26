# SOLO · Efecto de sumar dos lecturas de distinta calidad

[Antecedentes](SOLO_HISTORY.md) · [Continuidad breve](CONFIRMHOLD_RESULTS.md)

La pregunta es si una primera observación distorsionada puede estropear
una segunda que por sí sola habría pasado todos los controles de SIB1.
La prueba compara las dos decisiones sobre las mismas entradas recibidas
por el ESP32-S3. La segunda lectura de diagnóstico no interviene en el
seguimiento ni en la decisión primaria.

## Diseño prospectivo

- Una imagen de diagnóstico derivada de CONFIRMHOLD. Receptor temporal
  con promedio, s4 y s8, referencias reservadas, sin cambios de potencia,
  canal, alineación, cuantización, calendario, número de iteraciones o
  criterio de decisión. Se mantienen las validaciones de recepción
  y los vetos de [CONFIRM](CONFIRM_PROTOCOL.md).
- Primero dos reinicios técnicos 23 sin inversión, luego dos bloques
  nuevos de cuatro reinicios 2323 y 2323 sin inversión. Archivos
  solocheck.json, solo_a.json y solo_b.json. Los controles técnicos
  se excluyen del contraste, sin elegir los casos por resultado de CRC.
  Una sola ejecución de cada bloque, sin completar huecos con otras
  sesiones. Verificar la misma imagen antes de cada bloque y excluir
  reutilización de barridos. No sustituir registros.
- Ocho posiciones de calibración y 96 con método temporal B en cada
  reinicio. Las 48 parejas j empiezan en PH8 y terminan en PH103.
  Las primeras fases 0 o 2 corresponden a RV0 o RV2 y las segundas
  4 o 6 a RV3 o RV1 respectivamente. La paridad de las referencias
  de s8 es la de CONFIRMHOLD.
- En **todas** las parejas donde el receptor sumó tras calibrar,
  decodificar también solo la segunda. En las parejas con resto 0 o
  2 al dividir j por 8, repetir la segunda cuando sea fiable y no
  se haya sumado. Los 12 turnos previstos para este control se reparten
  seis por paridad. La suma tiene prioridad. Registrar los controles
  disponibles y los que se perdieron. Sin decisión basada en los
  resultados de la primera o la segunda fuera de la lógica original
  de la suma y del filtro de validez.
- Solo difusión pública de SIB1. Sin exportar muestras, palabras,
  identificadores o ubicación. Sin transmisión, conexión, perfiles
  ni credenciales. Se preservan el GPS y MicroCore.

## Equivalencia de las entradas

En la segunda presentación de LLR, conservar su valor antes de
sumarlo. La suma mantiene la saturación original. Cada componente de la
primera lectura ya consumido se reutiliza para la segunda. No restar
la primera de la suma saturada. En el control de identidad sin suma
reservar la segunda también cuando la primera se haya liberado y
join_state.current sea nulo. La longitud de la copia y su borrado se
gestionan de forma independiente.

La sombra corre después de la decisión original y sus máscaras de
control, con ambos trabajadores unidos, arena libre y las mismas
comprobaciones de fase, RV, asignación, tamaño, resultado e identidad.
Reutilizar el decodificador SI reinicializado y el mismo procedimiento
de ocho llamadas como máximo con un bloque de diagnóstico separado.
Restaurar todos los contadores incluso ante errores. Comparar salidas
solo en memoria. Aplicar los mismos rechazos de bloques uniformes,
CRC, prefijo y lectura UPER. Liberar y borrar los datos temporales
en cada camino de salida.

Los controles de identidad requieren los mismos bytes de salida en
los K/8 bytes, incluso con CRC fallido, la misma iteración de acierto
o agotamiento, el mismo CRC, prefijo y lectura UPER. Si las dos
decisiones de una suma validan, exigir su igualdad de bytes. Una
discrepancia de identidad o de validación final impide aceptar la
evidencia. No confundir un fallo interno del observador con un fallo
de decodificación.

## Transporte de indicadores

Se conservan las dos rondas Y1. Antes del primer Y1 se emiten dos rondas
de ocho paquetes cada una, seguidas de la línea SO1END. Cada paquete
es una línea SO1, espacio, 48 caracteres base64 canónicos sin relleno,
salto de línea. El contenido LE de 36 bytes es de formato
`<BBBBI6II`.

- Byte 0 versión 2 en la primera ronda y 130 en la segunda.
- Byte 1 grupo 0 a 7. Byte 2 modo 2 o 3. Byte 3 reservado a cero.
- Bytes 4 a 7 CRC32 IEEE sobre los primeros 101 bytes de cada una de
  las doce filas binarias Y1 de la ronda cero en orden desde PH8+12·grupo.
  El enlace excluye los cuatro bytes finales del CRC de cada fila y es
  idéntico en ambas rondas. Inicial cero y encadenamiento zlib.crc32.
  El CRC individual de los 105 bytes completos se valida por separado
  comparando la suma de comprobación de su cuerpo con el campo final.
- Seis filas de cuatro bytes para las parejas j de 6·grupo a 6·grupo+5.
  El primer byte tiene código en el nibble bajo. 0 sin sombra, 1 a 8
  llamada de CRC válido, 9 agotamiento y 10 error. Bit 4 UPER válido,
  bit 5 prefijo válido, bit 6 identidad comprobada, bit 7 error.
  Identidad significa igualdad completa en el control de repetición
  o coincidencia de contenido cuando suma y sola son válidas. Siempre
  cero si no procede. En una repetición sin aceptación con CRC fallido
  se requiere también identidad. Los tres bytes siguientes indican
  ciclos LE24 sin redondeo, positivos si se efectuó la medición.
  Sin sombra los cuatro bytes deben ser cero. Un desbordamiento invalida
  la sesión. No permitir código 10, bits de error ni valores ambiguos.
- CRC32 IEEE de los primeros 32 bytes, en los bytes 32 a 35.
- Después de ambas rondas, línea `SO1END count=48 err=0` para un
  barrido íntegro. Ante un fallo conservarlo como tal. Se validan
  cobertura, orden, sufijos, copias, modo, enlace a Y1, resultados y
  duración. Se guardan en row['solo'] únicamente los 16 cuerpos base64
  del registro como lista de cadenas y los contadores, bajo las claves
  packets, count y err. No se guardan líneas del terminal.

La aplicación usa 144 bytes de g_x0 después de JOIN y LATE y 48 bytes
de g_x1 después de ANCHOR. Verificar las regiones al compilar y no usar
parejas de calibración. Congelar el resultado primario antes de la
sombra. Conservar los K/8 bytes aun con CRC fallido, el estado exacto de
la iteración antes de gap_parsed y las señales de estructura originales
hasta la comparación, antes del borrado y de join_reset.

## Verificaciones y decisión

Sol B validó este diagnóstico condicionado a comprobar equivalencia,
saturación, borrado, límites, ausencias y transporte antes de medir.
Se requieren controles locales y una imagen verificada. Tanto en
el control como en la serie, en cada reinicio se exigen las dos rondas
de SO1 y de Y1, 104 inspecciones de cada subtrama, cuatro sondeos,
cero veto técnico y todas las condiciones heredadas de integridad.
Validar las sumas en ambos sentidos, incluyendo la obligación de
sumar cuando ambas fuentes son de confianza, la primera falló CRC,
K coincide y la segunda llega en la misma pareja con paso 2 y dt
positivo. Comprobar la decisión primaria completa y el estado de las
dos asignaciones. Exigir que no falte ninguna sombra solicitada y
que no aparezcan otras. Verificar controles de identidad del 100 %
de los disponibles y al menos uno por paridad en cada reinicio.

La entrada a la serie principal depende exclusivamente de la integridad
técnica, identidad, cobertura de los controles y conservación del
calendario completo de dos pasos positivos del control técnico.
No depende del número de éxitos del CRC o de una cantidad de perjuicios.
Informar el límite de 40 ms y la continuidad por separado. Una vez
abierta la serie principal se conservan ambos bloques. No reemplazar
un reinicio incompleto. Para cada bloque, exigir por separado 95
intervalos positivos de dos pasos de hasta 9.600.000 ciclos en cada
reinicio B, los doce bloques fijos con al menos un acierto y racha
máxima de ocho incluidos los extremos. Mostrar las 89 ventanas
móviles, los siete intervalos de calibración y el de transición.
Relacionar el coste de cada sombra con el intervalo posterior.
PH103 no tiene sucesor. El trabajo de diagnóstico no se descuenta.
La evidencia de calidad se evalúa aparte de los criterios de recepción
y cadencia. Sin promoción de la ruta ni acceso a ENDURANCE.

Informar todas las oportunidades, ausencias, vetos, aciertos, controles
y combinaciones. Para cada suma fiable clasificar el resultado en orden
suma y segunda sola. 11 son dos éxitos, 10 es ayuda, 01 es perjuicio y
00 es fallo de ambas. Desglosar por reinicio, fase y bloque e informar
el saldo (perjuicios menos ayudas) dividido por el número de sumas
comparables. Con cero comparables no hay saldo. No contar controles ni
reutilizar estas decisiones para aumentar el número de éxitos.

La comparación principal se limita a las sumas donde D0, D1 y D11
son estrictamente menores en la segunda lectura. La secundaria exige
además que T01, T23 y T11 mejoren estrictamente. Informar empates,
resto y total, giro, ceros y calidad de ambas observaciones. Un 01 en el
grupo principal demuestra un perjuicio puntual en esas entradas. Se
considera repetido si se observa en cada una de las cuatro combinaciones
de bloque y modo. La mejora relativa no define un umbral absoluto.
Los 01 fuera del grupo se comunican por separado. Si no hay 01,
el fenómeno queda sin observar. Si faltan lecturas comparables o
controles, indicar la limitación sin declarar equivalencia ni causa
física.

## Enmienda técnica anterior al primer uso físico

Durante la validación en PC del formato inicial, una prueba negativa
cambió un registro Y1 y recalculó su suma de comprobación sin cambiar
SO1. El lector no lo detectó. Al incluir el CRC individual en el
cálculo encadenado del grupo se obtuvo un único valor en 32 grupos
históricos de CONFIRMHOLD. Al enlazar solo los cuerpos se obtuvieron
32 valores distintos. La primera imagen, con huella
`7DB5C934835E12DD07838D275789B608EF6957255363BA91198F34FED080D0A0`,
se retiró antes de la primera carga. No consta como medición.

Astra y Sol revisaron la enmienda. La versión 2/130 indicada aquí
sustituye el borrador 1/129. Exigir rechazo de las dos versiones
antiguas aunque sus CRC sean válidos y de un Y1 alterado con sus
CRC individuales recalculados manteniendo SO1 intacto. Se mantienen
los controles originales de ambas rondas, los criterios y el
receptor. Estas comprobaciones detectan errores de registro y de
asociación de las filas.
