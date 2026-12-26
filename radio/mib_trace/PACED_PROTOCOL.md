# PACED · Pilotos y símbolos bajo los dos pesos de canal

[Qué ocurrió en MIDPOINT](MIDPOINT_RESULTS.md) · [Ventana de captura](MIDPOINT_PROTOCOL.md) · [Diseño de doble lectura](TWIN_PROTOCOL.md) · [Criterios de calidad por fase](TWIN_PHASE.md) · [Por sesión y por tiempo](TWIN_SESSIONS.md)

## Pregunta primaria

¿En los mismos símbolos tras ecualizar se repite, en los dos bloques
y ambos modos, el aumento de decodificaciones de SIB1 al ponderar por
la potencia estimada de cada pareja de recursos? ¿Cómo cambian la
coherencia de los pilotos reservados y la dispersión de magnitudes
entre reinicios con más y menos aciertos y entre aciertos y fallos
dentro de un reinicio? Todas las observaciones de campo proceden del
ESP32-S3, en recepción exclusiva de información pública de difusión.
La placa no usa credenciales, registro ni transmisión. Conservar solo
las medidas previstas, sin muestras, símbolos, identificadores ni
contenidos. Se mantienen MicroCore y las salvas.

La pérdida de dos informes Y1 en una ronda de MIDPOINT impidió abrir
las series. Se conservan su veto y sus archivos. Este protocolo no
estima la causa de la pérdida ni compara tasas de pérdida entre dos
versiones. No hay sustituciones ni reintentos.

## Único cambio físico

El código de captura, el calendario, la reserva, la sincronización y
la ecualización de MIDPOINT permanecen idénticos. Debe coincidir
dl_rar.c con la huella de TWIN y MIDPOINT. Solo se espacia la salida
del informe al finalizar el barrido, una vez almacenadas las decisiones.
T1, T1END, Y1 e Y1END conservan contenido y formato. Se mantienen
el puerto, la velocidad, la cola de Windows y el lector acumulativo
con su plazo original de 90 segundos desde el reinicio. No se
reconstruye una ronda con la otra.

En la consola 8N1 una línea T1 ocupa 101 bytes y una Y1 145 con
terminador CRLF. Usar dos veces el tiempo de una línea máxima y un
tick adicional para el desfase del primer tick de espera.

~~~text
espera = 1 + ceil(2 × (Y1_CHARS + 5) × 10 × Hz_tick / baudios)
       = 1 + ceil(2 × 145 × 10 × 1000 / 115200) = 27 ticks
~~~

Se esperan 306 pausas en cada informe normal, 96 tras T1, 208 tras
Y1 y dos tras los cierres. La suma nominal es 8,262 segundos. No es
una medición de la duración real de informe, ni una garantía de
vaciado de la cola UART o de llegada a destino. La pausa no entra en
ninguno de los intervalos de recepción.

## Comprobaciones antes de abrir la serie

* Comparar fuentes y configuración con MIDPOINT. Verificar ausencia
  de pausas nuevas en la captura y presencia solo en los cuatro
  lugares del informe. Usar el banco del PC en 32 y 64 bits con y
  sin comprobación de memoria. Contrastar las líneas y los errores
  incluidos los informes parciales y las escrituras cortas. Comprobar
  208 demoras en el caso parcial de 103 posiciones sin T1 y 306 en el
  informe completo, también si falla una escritura. Verificar la huella
  SHA-256 de la transferencia de control local
  cbcad80a06a98ba0e5f10a2d65ae8dbd3c8f8ca4cf7c8ffddb3583e590b7e3ec.
* Conservar la geometría en las 104 posiciones y los 5.356 intervalos
  acumulados del control anterior. Probar el rechazo de desplazamientos
  y finales fuera de límites, pérdidas de PH1 y PH2, daño, duplicado,
  desorden, vínculo inválido con CRC exterior correcto, fallo de
  cronología, cambio de imagen y repetición. Ejecutar los lectores
  en Python normal y optimizado. Los casos del PC validan el
  instrumento y no cuentan como recepciones.
* Reservar los 74 prefijos históricos de 96 posiciones y 24 barridos
  de 104, incluso si el reinicio fue vetado. Fijar las huellas del
  control MIDPOINT y su imagen, conservar 208/206 paquetes Y1 y
  cero/una línea dañada con ausencia exclusiva de PH1 y PH2 de la
  primera ronda del segundo reinicio. El histórico fija la exclusión
  y nunca aporta votos. Exigir a los nuevos datos ambas copias de
  cada medición y todos los enlaces. No desplazar las marcas de
  tiempo ni imputar huecos.
* Congelar las fuentes y el protocolo. Verificar secciones, símbolos
  y huellas de la imagen, y su correspondencia con la flash antes
  de cada serie. Una única imagen y una oportunidad por reinicio.

## Decisión y reproducción

Se heredan los requisitos completos de MIDPOINT, TWIN y sus anexos.
En pacedcheck.json exigir ambos controles, modos 23 e inversiones
00. En cada reinicio exigir 208 Y1 y 96 T1 con sus cierres y
todos sus vínculos verificados, cuatro sondeos, 104 inspecciones por subtrama,
103 transiciones de 2 y 6 pasos según la etapa, ambas fronteras de
la ventana, las condiciones de reserva y una identidad y una
comparación al menos por celda, sin errores técnicos. Solo tras
2/2 abrir paced_a.json y paced_b.json, cada uno con modos 2323 y con
inversión 0011 y 1100 respectivamente. Abrir B con independencia de
la dirección o los vetos en A. Los controles no se incorporan.

Para 8/8 reinicios íntegros hay 640 posiciones de comparación previstas
y 128 identidades. Las dos decisiones proceden de la misma ecualización
y se comprueban por CRC, estructura y coincidencia de bytes cuando
ambas aceptan. Registrar 11, 10, 01 y 00 con U en primer lugar, las
ausencias y los errores. Exigir el mismo signo estricto del saldo
01 menos 10 en al menos 5/8 reinicios, los dos bloques, los dos modos,
los cuatro cruces de bloque y modo, ambos órdenes y las cuatro fases
agregadas. Informar por separado si se alcanza la magnitud de 67/640.
Un veto impide decidir repetibilidad y magnitud. Se conservan los
datos válidos como descripción.

Comparar T01, T23, T11 y P11B de pilotos reservados, D0, D1, D11,
L, C, R y potencia final/inicial, ceros y recortes, desglosando por
clase y por sesión, fase y RV, orden y paridad. Las dispersiones
miden magnitudes antes de aplicar el peso y no miden EVM. Mantener los
estratos comunes, cruces de sesiones, pares vecinos y 40 parejas
temporales por sesión de TWIN. Mantener además los contrastes de
[potencia y peso](MIDPOINT_GAIN.md) y [referencias de prefijo](MIDPOINT_PREFIX.md).
Las posiciones de una sesión tienen dependencia temporal.

Los 96 diagnósticos de cada reinicio espaciados a 120 ms cubren
96/286 oportunidades separadas por 40 ms. Quedan 190 sin observar
por reinicio en ese tramo. No implican continuidad ni seleccionan
una variante de producción. El máximo de 9.600.000 ciclos de la
prueba continua sigue intacto.

Astra A propuso el diseño. Sol B comprobó los tamaños de línea, las
pausas y los límites de la reserva histórica antes de autorizar el ensayo.
