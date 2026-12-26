# Seguimiento del reloj y confirmación PBCH

**Diagnóstico retrospectivo de la misma serie ABBA.** No hay nuevos intentos físicos. [Manifiesto original](../manifest.json), [reglas previas](../protocol.md), [datos por rama](arms.csv), [ventanas](windows.csv), [posiciones](starts.csv) y [resumen](diagnostic.json). Para reproducir, ejecutar `python -B diagnose.py` en esta carpeta con Python y pyserial. El script verifica los registros sellados y reproduce el resultado anterior antes de desglosarlo.

## Qué se puede observar

01-A agotó 72 ráfagas con 15 detecciones PSS sin adquirir. No hay PBCH evaluable en ese intento. 02-B, 03-B y 04-A aportan 36 ventanas cada una. Sin exclusiones, sustituciones ni cambios de umbral. Se registraron 216 oportunidades de referencia, 164 aceptadas y 52 sin confirmar. Una referencia sin confirmar no demuestra ausencia de señal. No hubo errores técnicos declarados ni huecos en los registros esperados. La integridad del registro no garantiza la precisión de la medición.

Cada ventana combina dos planes de captura y dos predictores por plan. Los 864 bloques físicos se evaluaron dos veces, por lo que las 1728 evaluaciones no son independientes. Se reconstruyó el inicio redondeando (shift − offset) × 0,064 según adaptive.inc y rx_scan.inc, líneas 205–232 del árbol preparado en D:/SkynetScratch/mcrx01/main. La huella SHA-256 local de rx_scan.inc es d737b6ebaef4bcf2bd292ce8b0d5cb488762c8d117eac780aa98e4dae623670e. Ese archivo generado no está entre las 12 huellas previas.

- 368 posiciones quedaron fuera del intervalo 0–640. Coinciden con todos los rechazos, sin discrepancias. Ocurrieron al evaluar el predictor opuesto al centro de captura, 180 del fijo en cap1 y 188 del adaptativo en cap0.
- Hubo 1360 llamadas al decodificador. En 931 no se registró CRC válido. Las otras 429 dieron lecturas utilizables. El contador no indica si la llamada alcanzó la comprobación CRC.
- De las 432 combinaciones ventana/plan/predictor, 112 confirmaron, 277 tuvieron cero lecturas válidas y 43 solo una. Ninguna con dos o más quedó descartada por los criterios posteriores en esta serie. Se conservó la definición estricta original.

## Rama principal cap1 con predictor adaptativo

Se cuentan las referencias programadas cuatro y dos segundos antes de cada ventana. Su aceptación no mide la calidad instantánea del bloque PBCH. Cada celda de las tres primeras columnas de datos muestra confirmaciones sobre ventanas.

| Intento | 0 REF | 1 REF | 2 REF | Lecturas válidas | Primera ventana fallida | Primera pérdida tras éxito | Última pérdida sin recuperación observada |
|---|---|---|---|---|---|---|---|
| 02-B | 1/8 | 7/7 | 20/21 | 106/144 | 145 s | 145 s | 145 s |
| 03-B | 0/3 | 4/14 | 4/19 | 26/144 | 5 s | 20 s | 165 s |
| 04-A | 0/2 | 0/5 | 5/29 | 29/144 | 5 s | 20 s | 100 s |
| Total | 1/13 | 11/26 | 29/69 | 161/432 | | | |

No hubo rechazos en esta rama. De las 67 ventanas fallidas, 41 dieron cero lecturas válidas y 26 dieron una. Con dos referencias aceptadas hubo 40 fallos, 21 con cero y 19 con una. La falta de referencias recientes no explica esos 40 fallos. La variación entre sesiones impide interpretar los totales como un efecto causal.

En 02-B a los 145 s faltaban ambas confirmaciones de referencia. Volvieron a 146 y 148 s sin restablecer la confirmación PBCH de esta rama. En 03-B y 04-A a los 20 s hubo dos referencias aceptadas y cero lecturas válidas. En 04-A a los 100 s, tras referencias aceptadas en 96 y 98, hubo una lectura válida de cuatro. A los 180 s hubo cero de cuatro pese a referencias aceptadas en 176 y 178. Los intervalos abiertos quedan censurados al segundo 180. La resolución de cinco segundos no permite fechar la pérdida física exacta.

## Evidencia que falta

Los archivos TXT contienen telemetría, sin muestras I/Q, símbolos ecualizados, estimación de canal, CFO residual medido por bloque, métricas blandas ni motivo interno de salida del decodificador. El bloqueo de prefijo cíclico queda agregado por rama. No se distingue qué bloque lo obtuvo. No se puede atribuir el primer fallo físico a reloj, sintonía, canal o código. Para contrastarlo haría falta una reproducción idéntica de los bloques fallidos y sus vecinos, incluidos los controles exitosos y fallidos, con tiempo y configuración de captura y resultados por etapa de ambos decodificadores. No se modificó el dispositivo para obtenerlos.

## Control independiente de alcance limitado

[sss_control.py](sss_control.py) compila temporalmente con MSVC seis funciones sin cambios de srsRAN 4G, lib/src/phy/sync/gen_sss.c, revisión 9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a, blob 9ca936a05bd80486836dfc8a3d77804088e62bc5, AGPL-3.0-or-later. El arnés adapta las cabeceras. Ejecutar `python -B sss_control.py` desde el entorno de MSVC. [Resultados y huellas](sss_results.json). [Procedencia de la base](../../passive_validation/PROVENANCE.md).

La referencia independiente en Python usa registros de desplazamiento binarios y enumeración de pares por diagonales. Coincidieron 1008 secuencias sintéticas de 504 identidades en SF0 y SF5, 62496 componentes y cero discrepancias. Los 5040 controles negativos se distinguieron por comparación exacta. No se midió tasa de falsos positivos con ruido. Esto valida generación SSS solamente. El checkout parcial carece del decodificador PBCH y los registros no contienen muestras reproducibles. Queda sin contrastar el PBCH de la placa contra srsRAN.

Análisis exclusivamente local. Sin acceso al puerto serie, emisiones, registro de red, autenticación ni uso de perfiles reales. MicroCore y la salva GPS se conservaron. No se inició otra fase.

## Dictamen ABCD

Astra propuso, Sol validó el plan, Luna implementó y Sol reprodujo independientemente las cuentas y verificó las huellas y secuencias. PASS de integridad y diagnóstico observable. De 12 series se distinguen 8 primeras confirmaciones, 24 pérdidas y 16 recuperaciones. La causa física y la comparación de decodificación PBCH siguen sin resolver.
