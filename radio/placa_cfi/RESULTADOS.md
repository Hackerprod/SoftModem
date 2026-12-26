# Ensayos de recepción en placa del 22 de diciembre de 2026

**El receptor confirmó el MIB en 13 de 26 pruebas completas. Ninguna captura cumplió los requisitos de sincronización para evaluar el CFI.** El decodificador PCFICH y su control negativo quedaron sin ejecutar en placa. Los ceros en los contadores de CFI no permiten estimar su precisión ni la frecuencia de falsos positivos.

## Resultados por versión

| Registro | Pruebas | Ráfagas de búsqueda | MIB confirmados | SF5 por CRS / capturas | Coherencia máxima | Evaluaciones CFI |
|---|---:|---:|---:|---:|---:|---:|
| [CRS](ensayos_crs.json) | 7 | 276 | 4 | 24/24 | 0,591 | 0 |
| [PSS](ensayos_pss.json) | 10 | 474 | 3 | 17/18 | 0,606 | 0 |
| [Selección por ventana](ensayos_seleccion.json) | 9 | 306 | 6 | 34/36 | 0,541 | 0 |
| **Total** | **26** | **1056** | **13** | **75/78** | **0,606** | **0** |

Las 1056 ráfagas corresponden al contador `bursts` de búsqueda inicial. Cada confirmación del MIB habilitó otras seis capturas de 16 MS/s dirigidas a la subtrama 5 de tramas pares. Las dos rutas analizaron las mismas capturas cuando estaban disponibles. Los 13 aciertos cuentan órdenes con confirmación y pueden incluir observaciones repetidas de la misma celda.

## Dónde se detuvo la evaluación

- **CRS en las tres versiones.** De las 78 capturas con tiempo válido, 75 se clasificaron como SF5. Ninguna alcanzó la coherencia mínima de 0,80. El máximo observado fue 0,606.
- **PSS con selección global.** En 3 de 18 capturas se alcanzó el mínimo PSS de 0,30. Ninguna pasó la identificación SSS. Su máximo fue 0,165 frente al mínimo de 0,40. Esta versión comprueba el bloqueo del prefijo cíclico después de validar la identidad y la subtrama, por lo que su contador `p_lock=0` no mide la disponibilidad del bloqueo.
- **PSS con ventana de tiempo.** La última versión exige primero un bloqueo del prefijo cíclico. Solo 4 de 36 capturas lo consiguieron. Las cuatro cumplieron los límites temporales tras examinar ambas fases. Dentro de esa ventana el máximo PSS fue 0,268 y el máximo SSS fue 0,101. Se registró un máximo PSS bruto global de 0,447, también en la raíz prevista. Los máximos agregados no permiten atribuir ese pico a una captura con bloqueo.

Ambas variantes conservan los criterios de la ruta CRS. La ruta PSS exige coincidencia de celda y SF5, desfase residual absoluto del prefijo de hasta 3000 Hz y diferencia de hasta 1500 Hz respecto al PSS. Ninguna observación llegó a la comprobación de frecuencia.

## Trazabilidad

Los 26 registros tienen `complete=true` y `errors=0`. Cada consulta acumulativa de Monogoto registró cero eventos desde el 22 de diciembre de 2026 a las 19:18:45 UTC hasta el cierre de la orden correspondiente. La última consulta cubrió hasta las 19:34:04 UTC. Las ventanas se solapan y sus recuentos no se suman.

El firmware CRS original de `ensayos_crs.json` declara SHA-256 `7B2F5489F7D7B5AC1D103620BB66C3BCAE2F7F30070FAF171A3FFD64F744E484`. Su `app_main.c` y `cell_scan.bin` fueron sobrescritos durante el empaquetado del diagnostico de reloj y no se recuperaron; por eso no se puede verificar ni reproducir ese binario CRS con los archivos actuales, y su hash no coincide con el binario restaurado. La variante seleccionada si se recupero: el `app_main.c` y `cell_scan.bin` distribuidos son copias byte a byte de `variantes/seleccion/`; su binario coincide con `firmware` de `ensayos_seleccion.json`. Tambien se recupero `dl_rar.c` desde `D:\SkynetScratch\cfis3`.

Los registros reportan MIB confirmado en 13 de 26 pruebas completas. Eso si constituye recepcion de informacion publica de difusion LTE en esas pruebas. No se obtuvo evaluacion CFI: 75 de 78 capturas se clasificaron como SF5, ninguna alcanzo coherencia 0,80 y el maximo fue 0,606. Tampoco se registro actividad de red en las consultas indicadas; no hay evidencia de registro en la red. El resultado acredita la recepcion registrada del MIB, pero deja pendientes la validacion CFI/PCFICH y cualquier afirmacion de registro de red.
