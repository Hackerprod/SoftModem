# SOLOARENA · Segunda lectura aislada con memoria temporal

[Ensayo interrumpido por el observador](SOLO_RESULTS.md) · [Método de contraste](SOLO_PROTOCOL.md)

Los dos controles iniciales fallaron en las 43 sondas y no se incluye
ninguno en esta prueba. El receptor físico ESP32-S3 sigue limitado a
difusión pública de SIB1 en recepción pasiva. Ninguna emisión, conexión
a un operador ni uso de perfiles. Se mantienen la copia del GPS y
MicroCore. Se guardan solo medidas y contadores. No se exportan
mensajes, señales, identificadores, direcciones de memoria ni ubicación.

## Pregunta

El decodificador de la decisión primaria puede obtenerse desde su
reserva independiente o desde el espacio de trabajo temporal. El
observador anterior rechazaba la segunda posibilidad. Comprobar si
la placa emplea la memoria alternativa, si el segundo pase puede
reproducir exactamente los controles desde la misma clase de reserva
y si una primera lectura con mayor dispersión tras ecualizar estropea
en algún caso una segunda lectura que habría sido válida por sí sola.

Mantener el calendario, las reglas de suma, el aislamiento de las dos
decisiones y los criterios físicos y de calidad del protocolo SOLO.
En cada reinicio se mide la calidad T01, T23, T11 y la dispersión D0,
D1 y D11 de cada lectura fiable, incluso cuando se rechaza el CRC.
Las comparaciones usan solo sumas válidamente observadas, manteniendo
las otras oportunidades y causas de exclusión en sus denominadores.

## Calendario

Control independiente de dos reinicios 23 sin inversión en
soloarenacheck.json. Si pasa el criterio técnico, dos bloques
nuevos de cuatro reinicios 2323 sin inversión en soloarena_a.json
y soloarena_b.json, con la misma imagen verificada. Una sola serie
prevista y ninguna sustitución. Mantener 8 posiciones de calibración
y 96 posiciones consecutivas con el estimador temporal, 48 parejas
por reinicio, controles preasignados con j módulo ocho igual a cero
o dos cuando esa segunda oportunidad sea de confianza y no se sume.
Exigir las dos rondas de Y1 y SO1, cuatro sondeos por reinicio,
104 inspecciones por subtrama, controles completos e idénticos
de ambas paridades y el calendario de dos pasos positivos para
habilitar el contraste principal. La cantidad de aciertos y el
sentido de las diferencias no intervienen en este criterio.

El segundo bloque principal se conserva incluso si el primero falla.
La cobertura y el contraste se informan por separado del tiempo.
Se mantienen los 95 intervalos B de dos pasos en (0, 9.600.000]
ciclos por reinicio, doce bloques fijos de ocho con al menos un
acierto, racha máxima de ocho incluidos los extremos. Informar
los siete intervalos iniciales, la entrada en B y las 89 ventanas
móviles, así como el intervalo posterior a cada sonda que tenga
sucesor. Sin promoción ni habilitación de ENDURANCE.

## Procedencia de la memoria y límites

El registro de origen se toma al obtener efectivamente el decodificador
de la segunda lectura primaria y, por separado, el del pase de control.
Los valores son 0 sin confirmar, 1 bloque propio y 2 memoria temporal.
No guardar la dirección de una región temporal. La lectura primaria
mantiene su política de reserva. Después de congelar su decisión,
validar máscaras y unir a los trabajadores, reinicializar el decodificador
sobre memoria vigente. Conservar las entradas exactas y la cola de
16 ceros. Si está disponible el bloque propio se usa, en caso contrario
reservar desde el espacio temporal ya liberado, en una región nueva
sin solapamiento con la entrada y con alineación de 16 bytes. Ninguna
reserva permanente adicional ni segundo intento de obtener memoria
del sistema. Restaurar los contadores y borrar los datos temporales
aun en fallos de reserva o de verificación.

La ruta de ambos pases debe coincidir. Un uso registrado de la reserva
temporal demuestra que la ruta se activó para esa solicitud concreta.
Informar activaciones y controles de identidad por origen. Si solo hay
bloques propios la explicación de memoria temporal queda sin comprobar
en la placa. Ni el criterio técnico ni el número de comparaciones
dependen de cuántos bloques propios se obtengan. Esta serie no puede
identificar retrospectivamente el motivo de cada fallo de SOLO.

## Formato y errores

Se hereda el formato SO1 de SOLO v2 con los siguientes cambios.

- Solo versiones 3 y 131. Byte 3 contiene una máscara de seis bits.
  Un bit por pareja en el orden de las seis filas, de menor a mayor.
  Uno indica uso comprobado de memoria temporal por ambos pases.
  Cero indica bloque propio cuando la sonda es válida. Se exige cero
  en ausencia o error y en los bits 6 y 7. Las dos copias deben coincidir
  en todo salvo versión y CRC exterior. No cambiar el enlace de los
  doce cuerpos Y1 de 101 bytes. Se preservan todas las verificaciones.
- Los cuatro bytes de sonda ausente deben quedar en cero. Si la sonda
  requerida es válida, conservar estado y duración LE24 exactos. Un
  error se codifica como 0x8A seguido de causa, origen de la primaria
  y origen de la sombra. Los tres últimos bytes nunca son ciclos en
  ese caso. La sesión no se valida si hay errores, divergencias,
  datos sin duración, cobertura incompleta o cierres anómalos.
  Separar el lector diagnóstico de la admisión de una fila.
- Causas numeradas. 1 para entrada primaria o estructura incoherente,
  2 para asignación o pareja incompatible, 3 para argumentos o contexto
  de la sombra, 4 para memoria temporal ocupada, 5 para trabajadores
  o referencias activas, 6 para reserva o alineación de la entrada,
  7 para reserva o alineación del decodificador, 8 para origen
  diferente o sin verificar, 9 para error o contadores del turbo,
  10 para limpieza o restauración, 11 para incoherencia de CRC,
  prefijo o UPER, 12 para identidad y 13 para duración inválida.

## Contrastes y comprobaciones

Repetir exactamente las cuatro clases de [SOLO](SOLO_PROTOCOL.md),
sumada y sola en ese orden, con análisis principal de las tres
dispersiones menores en la segunda y secundario exigiendo además
mejora de las tres coherencias de pilotos. Para declarar repetición
del perjuicio en el principal se requiere al menos un 01 en cada una
de las cuatro combinaciones de bloque y modo. Si no existe ningún
01 se informa que no se observó el fenómeno, sin inferir equivalencia.
Conservar todos los denominadores, separar motivos de exclusión y
comprobar que no se reutiliza ningún barrido anterior.

Antes de medir, probar ambas rutas y su alternancia con las mismas
entradas en PC, límites, control de errores, aislamiento, identidad y
limpieza. Comprobar máscaras, copias, versiones, enlaces, rechazos y
el informe de calidad. Sin modificar los ficheros previos. Ningún
control sintético da crédito de recepción física.

Astra preparó el plan y Sol aprobó la implementación con las pruebas
indicadas. La máscara ocupa ocho bytes al final de g_x1 con comprobación
estática de capacidad y limpieza al inicio y al cierre. Comprobar
igualmente el desfase de alineación, la reserva parcial, la ausencia
de origen, la ocupación previa y una tarea auxiliar sin unir.

Dentro de un reinicio la reserva propia permanece mientras termina el
barrido. La secuencia de solicitudes válidas puede pasar de la memoria
temporal a la propia, nunca a la inversa. Verificarlo aun con ausencias
intermedias. Cada reinicio empieza sin esa información.
