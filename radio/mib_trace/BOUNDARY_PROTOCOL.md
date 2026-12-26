# BOUNDARY · Integridad de los contadores de signo en el ESP32-S3

Tras el fallo de [TRUTH](TRUTH_RESULTS.md), Astra A y Sol B proponen
separar la causa posible de una medición nueva. Se conservan intactos
el binario, el registro y el dictamen original. Se mantiene la recepción
física pasiva limitada a difusión pública, sin emisión, conexión,
credenciales, contenido exportado ni cambios en MicroCore o la salva GPS.
El coordinador identifica la aplicación de la placa por verificación
de flash contra el binario antes de cada serie. Agentes sin acceso al
puerto.

## Fase 1. Diagnóstico de cierre sin reescribir la aplicación

Dos reinicios con el firmware original, orden 23, inversión 00.
Aplicación truth.bin con SHA-256
`AD6AD37DC7116F6275F913879AB9F64A30F0F1066FC3B6CD97DDF1B5E2DEB08C`.
Observar solo los seis números del cierre TR1END íntegro y el recuento
de paquetes precedentes. Comprobar sintaxis y rangos enteros sin signo
de 32 bits salvo cycles de 64 bits. Mantener los rechazos del lector.

Solo se continúa con el cambio de almacenamiento si ambos muestran
count=0, err=1, self=1, calls=cycles=peak=0, cero paquetes, arranque
correcto y rechazo original intacto. Esta condición es compatible con
un fallo de memoria o de las precondiciones del informe. No identifica
la causa. Si count vale 44, separar los errores internos de confirmación,
pares pendientes, llamadas e impresión. Si self es cero, revisar la
autoprueba. Si se recibieron menos paquetes de los esperados con cierre
correcto, investigar transporte. Cualquier otro resultado requiere un
diagnóstico separado.

## Fase 2. Comprobación de la reserva y el informe

Solo ante compatibilidad en la fase anterior. Sustituir el acumulador
de 64 bits en memoria por dos palabras de 32 con acarreo y recomponer
la suma al final. Verificar la equivalencia, incluidos ambos límites
de palabra. Usar la misma dirección efectiva después de JOIN y LATE,
validar antes de convertir a un puntero al estado. Registrar al inicio
y al final únicamente indicadores booleanos de existencia, coincidencia
con LATE, espacio suficiente y alineaciones de cuatro y ocho bytes.
Distinguir los requisitos que solo se cumplen al final del barrido.
No guardar direcciones. No cambiar ninguna operación del estimador,
decodificador ni el formato de los informes TR1 e Y1.

En dos reinicios nuevos 23 e inversión 00 exigir el mismo protocolo
de integridad, mediciones utilizables en ambos, orientación coherente
de las directas, 44 TR1, 384 Y1, 192 inspecciones en cada subtrama,
ocho sondeos y 190 intervalos positivos de dos pasos. El límite exacto
de 40 ms se informa por separado. El único contraste de alineación
interpretable exige que la condición antigua de ocho falle y las demás
pasen en la misma ejecución. Un resultado compatible se aplica solo a
esa ejecución.

## Fase 3. Medición física de signos tras el control

Solo tras la validación anterior. Verificar el mismo binario y hacer
ocho reinicios independientes 23232323 inversión 00111100, sin
sustituciones, sin usar las dos fases diagnósticas en las estimaciones.
Mantener todas las definiciones y exigencias de [TRUTH](TRUTH_PROTOCOL.md),
incluidas integridad de 176 TR1, 1.536 Y1, 768 inspecciones por
subtrama, 32 sondeos y 760 intervalos. Evaluar con el mismo peso cada
estrato comparable y cada sesión. Presentar por separado la meta de
tiempo, la orientación y el contraste de errores en B.

## Diagnóstico complementario sin efecto en los criterios

Cuando los datos lo permitan, separar los contrastes entre dos directas
o dos rescatadas del análisis principal de una directa frente a una
rescatada. Dentro de cada estrato y de cada clase, tomar pares de tasas
e distintas. Para cada indicador por separado contar uno si T mayor o
D menor corresponde al e menor, medio si hay empate del indicador y cero
si no coincide. Promediar primero por estrato y luego por sesión con igual
peso entre los comparables. Presentar el número de cruces y de sesiones.
Este análisis descriptivo permite comprobar si la ordenación también
se observa a igualdad de desenlace. No cambia ninguno de los dictámenes.

## Formato específico

Antes del primer paquete TR1 o de TR1END, una línea
`BND begin=N finish=N ready=N`. Los dos primeros campos contienen
indicadores de disponibilidad en la apertura y el cierre. Las máscaras
son 1 reserva presente, 2 LATE coincidente, 4 espacio suficiente,
8 alineación suficiente para cuatro bytes y 16 alineación suficiente
para ocho. Se exigen dos valores iguales a 15 o 31 con ready=1 para
un barrido válido. Si no se llega al barrido los tres valores deben
ser cero y se conserva el intento no verificable. El cierre tiene
además sus propios contadores y número de paquetes.

La fase de diagnóstico previa está en trclose.json, las dos sesiones
de comprobación en boundarycheck.json y la serie independiente,
solo si se habilita, en boundary.json. Las últimas dos series emplean
el mismo binario boundary.bin.
