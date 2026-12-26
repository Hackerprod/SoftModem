# RESERVE · Reserva del propio decodificador para comprobar SPAN

Corrección de almacenamiento de SPANCHECK, fase propuesta con el nombre
provisional SPANFIX. Se conservan los archivos y el dictamen de
[la prueba fallida](SPAN_RESULTS.md). Todos los criterios y procedimientos
de [SPAN](SPAN_PROTOCOL.md) continúan vigentes, con el único cambio de
reserva descrito aquí. El caso anterior no se renombra ni se repite.

En la compilación RX usar una sola unión estática interna con alineación
16 y los miembros srsran_tdec_t y span_tones. Verificar en compilación
que la unión ocupa exactamente el tamaño del decodificador y que los
7.200 bytes de las tres rejillas caben. Pasar el primer miembro al
decodificador y solo el segundo miembro al par de inspecciones posterior.
El inicio del decodificador limpia el bloque antes de cada uso. El control
borra todos los tonos, incluidos los caminos fallidos. Los trabajos de
ambos núcleos terminan antes de liberar el préstamo. Sin segundo bloque,
reserva tardía del decodificador ni préstamo de la memoria de la arena.
Si faltan las condiciones, mantener controles y registrar el fallo.
Confirmar tamaño y alineación de la unión en el ELF de cada variante.

Se usará reservecheck en sombra (dos reinicios 23, inversión 00, 96 por
reinicio). Exigir 345.600 comparaciones efectivas, sin diferencias, ahorro
medio positivo en cada sesión una vez incluidos todos los costes de
copia, recuperación y borrado, y cada control del protocolo. Conservar
todas las interrupciones. Si y solo si supera las comprobaciones, reserve
activo, ocho reinicios 23232323, inversión 00111100, con las seis medidas
y todas las condiciones de calidad, pares, controles y 760 intervalos de
SPAN. Si cumple, reservehold 2323 inversión 0000, 104 posiciones y
confirmación continua como en SPAN. No se usan las medidas de una fase
en otra. Comprobar el arranque completo en cada una. Sin reintentos.
