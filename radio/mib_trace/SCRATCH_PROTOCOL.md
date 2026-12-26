# SCRATCH · Tres rejillas separadas después de la adquisición inicial

Los ensayos previos [SPANCHECK](SPAN_RESULTS.md) y
[RESERVECHECK](RESERVE_RESULTS.md) conservan sus dictámenes negativos.
Se mantiene la hipótesis física y **todo el protocolo de medición,
aceptación y secuenciación de [SPAN](SPAN_PROTOCOL.md)**. Esta serie
sustituye exclusivamente la forma de alojar los 7.200 bytes temporales.

Se conserva el arranque original. Al entrar en read_cfi, una vez
construidas las tablas REG y antes del bucle de inspecciones,
pedir tres bloques de 2 · NUSED · sizeof(int16_t), cada uno interno,
direccionable por byte y alineado a 16. Son 2.400 bytes por símbolo.
Una única reserva por bloque y barrido, fuera de las capturas. Verificar
tamaño por construcción, alineación y ausencia de solapamiento. Borrar y
liberar en la salida única de read_cfi después del último join_reset.
Registrar el tiempo de preparar y liberar por separado e incluir ambos
costes amortizados en el ahorro de cada sesión de sombra.

Conservar el decodificador de SI original, sin usar sus punteros ni el
espacio de trabajo del decodificador para almacenar tonos. No tocar
la referencia PSS, su memoria de trabajo ni otras fases. Solo si las
tres reservas son válidas se accede a ellas desde la misma inspección,
con los tres símbolos en su orden original. En caso de fallo de reserva
borrar y liberar todo lo obtenido, no reintentar ni usar reservas
parciales. Mantener ambas decisiones originales con BANK en error y
fallar la comprobación. Borrar los tres bloques al cerrar cada inspección
tras unir a los trabajadores incluso en caso de error. Mantener
exactamente el formato Y1 y BANK. Confirmar la inicialización en los
registros, la limpieza, el tiempo de copia, restauración y borrado y
la ausencia de errores, sin enviar datos de la señal al PC.

Nuevas series separadas, sin sustituciones. **scratchcheck** requiere
dos reinicios 23 con inversión 00, 192 inspecciones, dos rondas Y1
íntegras, 345.600 tonos comparados bit a bit con la ruta original,
cero diferencias, coste neto favorable en ambos y todos los vetos de
SPAN intactos. Solo entonces **scratch** con 23232323, 00111100,
ocho de calibración y 44 parejas por sesión. Se conservan las seis
medianas simultáneas en al menos cinco sesiones, T11 y D11 agrupados,
18 parejas ganadas sobre 176 y victoria en cinco de ocho, los 760
intervalos positivos de dos pasos, 768 inspecciones en cada subtrama y
todos los controles de señal y telemetría sin excepciones. Solo tras
selección **scratchhold**, cuatro reinicios 2323 con inversión 0000,
ocho de calibración y 96 continuos, 95 intervalos de dos pasos en la zona
B, 12 bloques cubiertos y racha máxima de ocho en cada sesión, mismos
controles de SPAN. Lectura pasiva de información pública exclusivamente.

## Registro de la reserva

Añadir tras Y1END y antes de BANK una única línea con ocho cantidades
enteras sin signo. El resto del transporte se conserva. Campo JSON pool.

~~~text
POOL calls=N got=N freed=N bytes=N err=N ready=N setup=N close=N
~~~

En un barrido con inspecciones calls=1, got=freed=3 (bloques obtenidos
y liberados), bytes=2400 por bloque, err=0, ready=1 si la reserva inicial
quedó completa, setup y close ciclos de preparación y liberación mayores
que cero. Si no se entra en read_cfi, todas las medidas quedan en cero.
Si hay fallo, err toma 1 para memoria nula, 2 para alineación, 3 para
solapamiento, 4 para estado inesperado o ciclo de vida incorrecto.
Sin activar si los contadores fallan. Exigir BANK.orig mayor que la
suma de BANK.save, BANK.load, BANK.wipe, POOL.setup y POOL.close en
cada sesión de comprobación. Conservar el indicador de estado y las
cuentas originales en caso de fallo.
