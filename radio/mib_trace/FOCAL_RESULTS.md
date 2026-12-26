# FOCAL · Límite de la medición

[Protocolo anterior al ensayo](FOCAL_PROTOCOL.md) · [Verificación](FOCAL_INTEGRITY.md) · [Contrato](FOCAL_WIRE.md)

**Control técnico FAIL 0/2.** Los dos reinicios terminaron con
ERR init=-42 antes de READY. El 26 de diciembre de 2026 se probó la
imagen en el ESP32-S3 por COM4 y se comprobó que coincidía con la
compilación. Se conservan los dos intentos en focalcheck.json.
No se abrieron los bloques A y B.

| Modo e inversión | Duración del intento | Sondeos | Y1 | C1 | F1 | Estado |
|---|---:|---:|---:|---:|---:|---|
| 2, 0 | 1,20 s | 0/4 | 0/208 | 0/96 | 0/32 | ERR init=-42 |
| 3, 0 | 1,20 s | 0/4 | 0/208 | 0/96 | 0/32 | ERR init=-42 |

Cero de 160 comparaciones y cero de 32 identidades observadas. No
existen denominadores válidos para aceptación, calidad de pilotos,
dispersión, margen o elección de CFI. Tampoco se puede evaluar el
efecto de la inicialización del selector de srsRAN ni habilitar la
prueba de recuperación de asignaciones.

## Primera diferencia observable

En receiver de la imagen generada, app_main.c líneas 3284 a 3287,
la reserva de 16.384 bytes para g_x0 ya pasó. El valor −42 aparece
al fallar pss_init. En apps/cell_scan/main/pss.c líneas 13 y 40 a
49, la única salida de error se produce cuando falla al menos una
de las dos reservas de 24.576 bytes con alineación de 16. Se liberan
las dos. El código de error no indica cuál falló ni la distribución
de los bloques del heap durante ese paso. El total libre medido
después de arrancar otra imagen no describe el mayor bloque contiguo
antes de esa reserva.

La aplicación FOCAL añadió 960 bytes de registros estáticos y desplazó
el principio del heap 976 bytes. El fallo es anterior a toda medida
de señal. Queda por contrastar una ubicación de los registros que
mantenga disponibles las reservas iniciales, con idénticos algoritmo,
criterios, señales de control y formato de medición.

Sol D confirmó el veto, las dos comprobaciones de reloj, las huellas
de imagen y ELF, y el lugar de retorno en código y desensamblado.
No se contabiliza pérdida de recepción antes de iniciar el receptor.
