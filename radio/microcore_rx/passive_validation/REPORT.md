# Validación independiente de recepción LTE

La serie se fijó antes de abrir el puerto. Se usó la misma placa ESP32-S3 con MicroCore y el módulo lte_joint ya cargado. Sin transmisiones ni perfiles celulares. Cada intento comenzó con una búsqueda nueva, sin reiniciar la placa. La serie evalúa capturas nuevas en un solo receptor y entorno.

[Protocolo](protocol.md) · [Huellas previas](protocol.json) · [Manifiesto](manifest.json) · [Procedencia](PROVENANCE.md) · [Resultados](results.json)

## Adquisición y seguimiento

A corresponde a 2165000 kHz y B a 2165040 kHz. Cada fila representa un intento, incluidos los que no llegaron al seguimiento. La confirmación de referencia exige al menos una ventana PBCH estricta con el brazo 0. La activación es la primera ventana con el reloj alternativo activo. NE indica que el dato no es evaluable.

| Intento | Origen | Estado | PBCH 0 | Activación (s) | Ajustes | Ventanas activas | Cobertura activa | Rivales |
|---|---|---|---|---|---|---|---|---|
| 1A | rescued | complete | Sí | 15 | 19 | 10 | 20/20 | 0 |
| 2B | direct | complete | Sí | 15 | 20 | 10 | 20/20 | 0 |
| 3B | rescued | complete | Sí | 15 | 19 | 10 | 20/20 | 0 |
| 4A | rescued | complete | Sí | 15 | 17 | 10 | 20/20 | 0 |
| 5B | direct | complete | No | 15 | 19 | 10 | 20/20 | 0 |
| 6A | direct | complete | Sí | 15 | 18 | 10 | 20/20 | 0 |
| 7A | direct | complete | Sí | 15 | 20 | 10 | 20/20 | 0 |
| 8B | direct | complete | Sí | 15 | 19 | 10 | 20/20 | 0 |

Con inicio de seguimiento 8/8. Sesiones completas 8/8. Confirmación de referencia 7/8. Sin adquisición 0. Fallos técnicos 0.

## Decodificación sobre capturas compartidas

El orden de los brazos es SF0 con portadora fija, SF5 con portadora fija, SF0 con mediana y SF5 con mediana. La columna G/P/A/N compara SF5 contra SF0 a portadora fija y cuenta ganancias, pérdidas, ambos válidos y ninguno válido. Cada ventana exige las dos tramas válidas, coherencia entre bloques, CRC válidos y controles negativos limpios. La última columna solo evalúa el punto de 60 segundos.

| Intento | Total /12 | Activas | G/P/A/N | Δ pp | Final 60 s |
|---|---|---|---|---|---|
| 1A | 12/12/10/8 | 10/10/8/6 | 0/0/10/0 | +0.00 | 1/1/1/1 |
| 2B | 12/12/10/11 | 10/10/8/9 | 0/0/10/0 | +0.00 | 1/1/0/0 |
| 3B | 12/12/11/11 | 10/10/9/9 | 0/0/10/0 | +0.00 | 1/1/1/1 |
| 4A | 12/12/12/11 | 10/10/10/9 | 0/0/10/0 | +0.00 | 1/1/1/0 |
| 5B | 0/0/0/0 | 0/0/0/0 | 0/0/0/10 | +0.00 | 0/0/0/0 |
| 6A | 11/10/9/10 | 9/8/7/8 | 0/1/8/1 | -10.00 | 1/1/0/0 |
| 7A | 11/11/10/9 | 9/9/8/7 | 0/0/9/1 | +0.00 | 1/1/1/1 |
| 8B | 12/12/11/11 | 10/10/9/9 | 0/0/10/0 | +0.00 | 1/1/1/1 |

| Intento | Ajustes | Capturas activas | Válidas 0 | Válidas 1 | Válidas 2 | Válidas 3 |
|---|---|---|---|---|---|---|
| 1A | 19 | 20 | 20 | 20 | 17 | 15 |
| 2B | 20 | 20 | 20 | 20 | 17 | 18 |
| 3B | 19 | 20 | 20 | 20 | 19 | 19 |
| 4A | 17 | 20 | 20 | 20 | 20 | 18 |
| 5B | 19 | 20 | 0 | 0 | 4 | 5 |
| 6A | 18 | 20 | 19 | 18 | 17 | 18 |
| 7A | 20 | 20 | 19 | 19 | 17 | 15 |
| 8B | 19 | 20 | 20 | 20 | 19 | 18 |

Estimación principal con igual peso por sesión evaluable (8 sesiones, 80 ventanas) de -1.25 puntos porcentuales. Sensibilidad sobre todas las activas de -1.25 puntos. Las observaciones sucesivas no son independientes.

## Pérdida de referencias en reproducción

A los 15 segundos se congelan la pendiente y el intercepto del control. Se predice cada observación posterior antes de incorporarla. Cada columna indica mediana y percentil 95 del error absoluto en microsegundos, seguidos del número de errores menores de 2 µs. El denominador es el número con predictor previo activo. Se conservan las capturas originales centradas por el reloj en vivo. El ensayo no reproduce un apagón físico ni mide decodificación durante un apagón.

| Intento o intervalo | Elegibles | Con modelo | SF0 vivo | SF0 congelado | SF5 previo |
|---|---|---|---|---|---|
| 1A | 18 | 18 | 0.146 / 0.676 / 18 | 2.223 / 6.130 / 8 | 0.415 / 0.904 / 18 |
| 2B | 18 | 18 | 0.161 / 0.432 / 18 | 0.376 / 1.931 / 18 | 0.421 / 1.242 / 18 |
| 3B | 17 | 17 | 0.343 / 0.427 / 17 | 0.685 / 1.675 / 17 | 0.319 / 0.663 / 17 |
| 4A | 16 | 16 | 0.320 / 0.413 / 16 | 0.576 / 0.941 / 16 | 0.396 / 0.825 / 16 |
| 5B | 17 | 17 | 0.125 / 0.406 / 17 | 1.270 / 2.330 / 15 | 0.458 / 0.826 / 17 |
| 6A | 17 | 17 | 0.320 / 0.439 / 17 | 1.587 / 2.978 / 11 | 0.443 / 1.133 / 17 |
| 7A | 18 | 18 | 0.172 / 0.574 / 18 | 1.010 / 1.618 / 18 | 0.487 / 0.973 / 18 |
| 8B | 18 | 18 | 0.190 / 0.427 / 18 | 0.340 / 0.966 / 18 | 0.320 / 1.091 / 18 |
| [0,10) | 30 | 30 | 0.146 / 0.574 / 30 | 0.477 / 0.807 / 30 | 0.386 / 0.837 / 30 |
| [10,20) | 31 | 31 | 0.152 / 0.370 / 31 | 0.720 / 1.477 / 31 | 0.433 / 0.828 / 31 |
| [20,inf) | 78 | 78 | 0.314 / 0.427 / 78 | 1.344 / 4.691 / 60 | 0.409 / 1.074 / 78 |
| Total | 139 | 139 | 0.173 / 0.427 / 139 | 0.827 / 3.188 / 121 | 0.410 / 0.992 / 139 |

## Reproducción local

Ejecutar `python -B evaluate.py` desde esta carpeta para verificar las huellas y reproducir el análisis. `python -B report.py` genera este documento y los datos ampliados. Conservar las trazas en local. El capturador rechaza la sobrescritura de la serie.

## Cierre D12

**PASS de integridad y reproducción.** Sol verificó los ocho registros y las huellas de los artefactos fijados previamente. El protocolo y los auditores base se fijaron antes de comenzar. Los scripts de agregación y presentación se terminaron después. La comparación no demostró superioridad de SF5 en decodificación.

El reloj SF5 mantuvo un error inferior a 2 µs en las 139 observaciones emparejadas de la reproducción. El reloj SF0 en vivo también lo logró, con menor error mediano. El control congelado lo consiguió en 121. Durante la sesión 5B hubo 19 ajustes de reloj y ninguna ventana confirmada en los cuatro brazos. Esto justifica separar la sincronización de la lectura de datos.

Siguiente hito propuesto, pendiente de coordinación con Dot, aislar la pérdida de decodificación en casos como 5B y evaluar la recuperación con pérdidas controladas de referencias en recepción pasiva. No se inició un ciclo posterior.
