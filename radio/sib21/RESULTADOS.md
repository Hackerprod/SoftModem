# Resultado en el ESP32-S3

**No se confirmó el MIB en esta campaña. CFI y SIB1 siguen sin evaluación física válida.** Los resultados anteriores de otros receptores no se incluyen en los denominadores. Este ensayo no demuestra una respuesta de la torre ni una conexión.

| Registro | Comandos completos | Ráfagas | PSS | SSS fuertes | Débiles provisionales | Sondas positivas | Oportunidades PBCH | Errores finales |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| trials.json | 6 | 252 | 31 | 0 | Sin medir | 0/0 | 0 | 0 |
| alternate.json | 6 | 576 | 75 | 0 | Sin medir | 0/0 | 0 | 0 |
| weak_ready.json | 6 | 252 | 35 | 0 | 6 | 8/8 | 24 | 24 |
| stack16.json | 6 | 252 | 33 | 0 | 3 | 4/4 | 12 | 0 |
| stack16_alt.json | 6 | 576 | 71 | 0 | 2 | 4/4 | 12 | 0 |

Los cinco grupos suman 30 comandos completos y 1908 ráfagas. Se observaron 245 picos PSS sobre el umbral. La sonda a una segunda tasa comprueba el pico. No identifica por sí sola una celda. Las 48 oportunidades PBCH corresponden a 8 comandos, con 6 oportunidades por comando. Hubo 24 errores y 24 resultados sin CRC válido. La versión final llegó a PBCH en los comandos 4 y 6 de la serie nominal y 1 y 4 de la alternativa. Las otras ocho ejecuciones de esa versión no seleccionaron candidato.

## Incidencias conservadas

- weak.json registra un comando interrumpido antes de obtener contadores. La categoría reset_or_error no permite deducir si se reinició la placa. Se añadió espera explícita de READY. El registro separado weak_ready.json contiene los seis comandos posteriores.
- early.json registra el fallo de inicio -12 con la reserva anticipada y pila de 24 KiB. No se ejecutaron comandos de medida con esa imagen. La variante posterior usa la pila de 16 KiB de NoModem. Reservó primero el espacio de trabajo de 27 KiB y quedó con 43040 bytes internos libres y un bloque máximo de 14848 bytes al iniciar. Esta combinación evitó los errores anteriores en las 24 oportunidades finales. La versión anterior no registró los códigos necesarios para demostrar su causa. Queda pendiente medir recursos durante SI.

## Alcance y siguiente contraste

El banco de PC validó selección de candidatos, referencia matemática de CFI, tabla de recursos de dos puertos y lectura de campos SIB1 en seis mensajes UPER sintéticos con doce negativos. No cubre la cadena física completa. El punto de comparación siguiente es el método anterior de adquisición y calibración de MicroCore frente a esta adaptación, alternados en la misma sesión con igual presupuesto. Es necesario recuperar las dos lecturas de MIB antes de evaluar CFI y SIB1.

Se restauró la aplicación MicroCore con verificación de la memoria flash y se recargaron sus nueve módulos. Se comprobó la huella de la salva GPS. No se realizó registro en red ni se usó una SoftSIM.

Sol D dio PASS a la integridad de los registros locales y FAIL al objetivo físico. El auditor distingue estructura de errores internos. El registro agregado y las huellas locales no sustituyen una atestación remota ni permiten reproducir la señal original.
