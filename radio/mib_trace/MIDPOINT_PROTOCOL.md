# MIDPOINT · Comparación emparejada con el símbolo final completo

[TWIN y su límite de cobertura](TWIN_RESULTS.md) · [Comparación sobre las mismas componentes](TWIN_PROTOCOL.md) · [Pilotos y distorsión por fase](TWIN_PHASE.md) · [Comparación por sesión y entre mitades](TWIN_SESSIONS.md)

## Pregunta y alcance

En el segundo control de TWIN la ponderación W recuperó 25 de 29
lecturas que U había perdido. En el primero tres finales de símbolo
quedaron fuera de la captura. ¿Se repite la ventaja de W y en qué
condiciones de pilotos y dispersión, si se sitúa el milisegundo de
interés en el centro del banco disponible?

Este ciclo conserva el fallo de integridad de TWIN y usa una imagen
y conjuntos nuevos. Se heredan el diseño, controles, veto por reinicio,
contraste de los dos pesos, diagnósticos y restricciones de TWIN. Solo
se cambia físicamente el adelanto de la inspección de SI. No se cambia
el ajuste del reloj, el origen de la rejilla, el instante proyectado de
la subtrama, la adquisición original, la calibración del portador, la
ventana de búsqueda del prefijo ni el decodificador. Ambos pesos parten
de las mismas componentes y pasan por los mismos controles. No es una
comparación aleatorizada entre ambos adelantos.

Solo recepción de información de difusión pública de SIB1. No usar
credenciales de abonado en la placa, emitir, transmitir tráfico,
iniciar registro ni conservar identificadores, muestras o símbolos.
Se conservan MicroCore y las salvas anteriores. La telemetría recoge
mediciones numéricas del control y las decisiones.

## Geometría y validación previa

A 16 millones de posiciones por segundo hay 16.000 en un milisegundo
y el banco admite 16.380. La mitad de las 380 posiciones libres son
190. Para CPU a 240 MHz se adelanta el disparo solicitado

~~~text
adelanto = (burst_n − 16 × 1000) × MHz / (2 × 16)
         = 2850 ciclos = 11,875 microsegundos
~~~

respecto al instante proyectado. En la versión previa eran 4.800
ciclos. La diferencia de 1.950 ciclos se aplica solo en read_cfi.
No deducir el adelanto de una tasa de éxitos. Comprobar por separado
la integridad de la configuración, el tamaño del banco, la divisibilidad
y las unidades. Comprobar igualdad de dl_rar.c con TWIN y que la
única diferencia de ejecución de app_main.c esté en ese disparo.

El controlador de captura espera el ciclo solicitado y toma una
marca al armar la captura. El retraso de la marca es 2850 − offset según el
registro de cada posición. No mide la latencia de radio. Verificar la marca de tiempo original y
el margen absoluto de cada disparo, además de las diferencias entre
ellos. El tiempo real desde la marca hasta el inicio proyectado es
el offset. No sustituirlo por el adelanto programado ni compensar
otra vez la latencia. La implementación de referencia está en
`src/components/esp_sdr/src/esp_sdr_rx.c` de la copia de compilación,
funciones wait_for_capture y capture_locked, SHA-256
`10A4BA2EC3272B8F4E82F50844AC89BBC2801EC300CE768EED2495927BC0535D`.

En todas las posiciones PH0 a PH103, incluidas las de calibración,
identidad y ausencia de asignación, calcular a partir de Y1 y PH

~~~text
0 ≤ offset ≤ 2850
nominal = floor((8 × offset + 62) / 125)
inicio = nominal + cp
margen izquierdo = floor(25 × inicio / 24)
margen derecho = 16379 − ceil(25 × (inicio + 15359) / 24)
~~~

Los dos márgenes deben ser no negativos. El intervalo de inicio es
0 a 364, inclusive. Se exige además de la FFT el prefijo completo
por el extremo izquierdo. Mantener la verificación original de
la FFT por la derecha incluso cuando se necesite el vecino de
interpolación. El receptor busca el prefijo en un radio de 400
posiciones de entrada. El banco nuevo cambia qué parte de esa región
se observa. Tratar el índice devuelto como entero con signo, incluido
el que procede de la segunda búsqueda de prefijo. Si no encuentra referencia se conserva su
retorno nominal original, lock=0 con cp=0. El caso lock=1 con cp=0
también es posible. Un inicio fuera de límites veta el reinicio
entero. No recortar, descartar posiciones individuales para aprobar
el resto, ni forzar el nominal para salvar una detección inválida.

Probar offset −1, 0, 2.850 y 2.851 y los inicios −80, −1, 0, 182,
361, 364, 365, 366. Comprobar en particular que −80 cubre la primera
FFT pero no el prefijo completo, 361 termina exactamente en 16.375,
364 exige 16.379, 365 y 366 exceden por una y dos posiciones. Inyectar
errores en las distintas clases, duplicados, alteraciones con CRC
recalculado y fallos de cronología. Probar en PC el adelanto absoluto
con una copia temporal del banco y tamaños reales. Verificar que no
se alteran las funciones que se reutilizan. Usar Python normal y
optimizado, comprobar las secciones del ELF, símbolos y huellas, y
verificar la escritura en la placa.

## Comprobación aritmética anterior a la medición

Se reconstruyeron los 7.088 inicios disponibles entre SPAN y TWIN
con 50 barridos de 96 posiciones y 22 de 104. Se usaron los índices
de Y1, contrastando los ejemplares disponibles y sus CRC con los
campos PH. Entre los registros vetados se conservaron BALANCE 8 con
190 de sus 192 ejemplares y TONE 6 con 191 de 192. Ambos tienen las
96 posiciones representadas al reunir las dos rondas. Esta
cuenta no concede a ningún reinicio admisión para contrastar métodos.

En los 7.088 inicios había 2.687 detecciones de prefijo, una latencia
de 88 a 126 ciclos, correcciones de −48 a +66 y posiciones iniciales
de 253 a 366. Restando 1.950 al offset antes del redondeo y conservando
hipotéticamente la misma corrección, los inicios irían de 129 a 242
y los márgenes mínimos izquierdo y derecho serían 134 y 127. Cambiar la
ventana puede afectar los datos y el pico realmente elegido. No se usa
esta cuenta como resultado físico del nuevo receptor.

## Nuevos datos y criterio de decisión

Reservar los 72 prefijos históricos de 96 posiciones y los 22
barridos de 104, incluidos ambos controles de TWIN. Para MIDPOINT
usar `midpointcheck.json` con modos 23 e inversión 00. Solo si el
control técnico logra 2/2 abrir `midpoint_a.json` y
`midpoint_b.json`, con modos 2323 e inversiones 0011 y 1100. Abrir B
independientemente del resultado de A. Usar la misma imagen verificada
en las tres series. Mantener una oportunidad por intento sin sustituir
ni reetiquetar ningún veto. Conservar los dos controles separados de
la serie principal y los ceros de cobertura explícitos.

Cada reinicio conserva la calibración de TWIN y 96 posiciones
individuales a 120 ms. Se mantienen 80 comparaciones de U y W y 16
identidades programadas con inversión de orden, paridad y fase. Son
640 comparaciones y 128 identidades para ocho reinicios principales.
Exigir el mínimo de una identidad y una comparación comprobables
por celda del diseño, sin ningún error técnico. Mantener los demás
requisitos físicos y de transporte de TWIN. Las 96 posiciones entre
PH8 y PH103 son 96 de las 286 oportunidades cronológicas a 40 ms del
tramo. No demuestran continuidad a 40 ms.

Por sesión y agregado informar latencia, nominal, detecciones, ajuste,
mínimos de ambos márgenes, asignaciones, ausencias y errores. Por
sesión, orden, modo, fase con su RV y clase informar los indicadores
de pilotos reservados, dispersión de magnitudes, potencias, ceros,
recortes y decisiones del plan anterior. Distinguir valores medidos
antes de ponderar de los que cambian con el peso. Mantener las
comparaciones de sesiones de mayor y menor aceptación, ordenaciones
por vecinos, método de estratos comunes y 40 parejas temporales por
reinicio de TWIN_PHASE y TWIN_SESSIONS. No condicionar las comparaciones
a un éxito de la otra ruta ni inferir recorridos para posiciones sin
asignación.

Con las ocho sesiones admitidas, el saldo de W es 01 − 10. Para
declarar dirección repetida se exige el mismo signo estricto en
al menos cinco de ocho sesiones, ambos bloques, ambos modos, los
cuatro cruces de bloque y modo, ambos órdenes y las cuatro fases
agregadas. Una observación de 11 exige coincidencia de los datos.
Se informa por separado si se alcanzan 67 de 640 de magnitud absoluta.
Si falta integridad no hay dictamen de repetibilidad ni magnitud.
No se selecciona firmware de producción a partir de este diagnóstico.
