# La reserva completa antes de la adquisición impide el arranque

[Protocolo](RESERVE_PROTOCOL.md) · Registro (`reservecheck.json`, archivo local) · Imagen (`reservecheck.bin`, archivo local)

La imagen contiene una única reserva de 9.152 bytes en memoria interna,
alineada a 16 bytes. La misma aplicación que en SPANCHECK falló en
los dos reinicios de comprobación, modos 2 y 3, inversión 00. Los dos
pasaron la comprobación del reloj y reportaron `ERR init=-42` antes
de completar la inicialización de la búsqueda de sincronización.

Sol D verificó la unión en el ELF y el calendario. La sección
`.dram0.bss` creció de 32.232 a 41.384 bytes. La aplicación había
conseguido los primeros 16.384 bytes para su memoria temporal.
`pss_init` solicita después dos bloques de 24.576 bytes cada uno.
Faltó al menos uno de ellos. El error no distingue qué bloque falló,
ni permite separar memoria total insuficiente de falta de espacio
contiguo en ese instante.

**PASS de la disposición en el binario. FAIL de arranque y activación.**
No hubo inspecciones en ninguna de las 192 posiciones, ni paquetes
en las 384 copias previstas, ni comparaciones de señal. No se pueden
calcular calidad, cadencia ni ahorro. Se conserva esta serie sin
sustituciones. La comprobación separada en Monogoto entre las 06:24:22
y las 06:24:38 UTC del 26 de diciembre no detectó eventos ni sesión.

~~~text
python -B reserve_metrics.py reservecheck.json $Stage
~~~

La salida 2 es la esperada al aplicar los criterios de activación.
