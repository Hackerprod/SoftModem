# Diagnóstico de continuidad MIB en ESP32-S3

La posición de la ventana de lectura explica parte de las pérdidas. El receptor pudo verificar la progresión del número de trama entre lecturas separadas. Sigue sin demostrarse estabilidad prolongada. Se midió solo difusión pública en recepción pasiva. No se probó CFI, SIB1, transmisión ni conectividad de datos.

## Comparación sobre las mismas muestras

Las oportunidades se numeran desde 1. Cada variante decodificó en la placa con su propio historial. Las correcciones temporales tienen resolución de 1/15,36 MHz. No se suman aciertos de varias ramas sobre una misma captura.

* En repeat, sesión 6, el ajuste inicial de −14 muestras (−0,91 µs) recuperó la primera lectura. La ruta CP obtuvo las lecturas 1, 2, 4 y 8. La nominal obtuvo 2, 4 y 8. En las 23 posteriores a la primera no hubo bloqueo CP y ambas rutas usaron el mismo inicio. Fallaron las últimas 16.
* En timing, sesión 3, se observó −42 muestras (−2,73 µs) en la tercera oportunidad. Mantener ese desplazamiento a partir de la cuarta recuperó 3/21 (4, 5 y 12). La ruta original, la nominal y la inversa obtuvieron 0/21 cada una. Se perdieron las últimas 12. En la sesión 4 no hubo referencia para congelar y la original obtuvo 0/24. El paso de 11 tramas recorrió las cuatro fases relativas del bloque.
* En combined, 24 oportunidades estrictas y 96 provisionales, la corrección del redondeo del sintetizador y la original acertaron en la misma oportunidad provisional, sesión 2, lectura 22. Los dos cambios de frecuencia de signo contrario de 4 kHz obtuvieron 0/120 cada uno. El ensayo control previo no adquirió y no aporta comparaciones.
* En slope_repeat, sesión 2, restar el desplazamiento proyectado desde la primera captura recuperó las oportunidades 4, 6, 11 y 17 (−8, −13, −26 y −42 muestras). Las otras dos rutas de referencia y el signo contrario dieron 0/23 en el mismo conjunto elegible. Las últimas siete se perdieron. El signo se comprueba en assign_pair de slope_main.c. Los bits 0 y 1 son CP y nominal, 2 conserva el ajuste, 3 y 4 restan y suman la deriva al ajuste conservado, 5 y 6 restan y suman la deriva al nominal.

La magnitud de 23,8636 muestras/s (1,55 ppm equivalentes) procede de 37 pares dependientes de timing, sesión 3, con 28 del mismo grupo y sin confirmación de SF0 por CRS. Es una hipótesis temporal ensayada en sesiones nuevas. No mide directamente el oscilador. Los desplazamientos de los aciertos son valores aplicados y no estimaciones independientes del error exacto.

## Cobertura física

| Serie | Reinicios | Estrictas | Provisionales | Sin selección | Oportunidades | MIB válidos únicos por captura | Sesiones con confirmación |
|---|---:|---:|---:|---:|---:|---:|---:|
| results | 6 | 1 | 0 | 5 | 24 | 0 | 0 |
| repeat | 6 | 1 | 0 | 5 | 24 | 4 | 1 |
| control | 6 | 0 | 0 | 6 | 0 | 0 | 0 |
| timing | 6 | 2 | 0 | 4 | 48 | 3 | 1 |
| combined | 6 | 1 | 4 | 1 | 120 | 1 | 0 |
| slope | 6 | 0 | 4 | 2 | 96 | 0 | 0 |
| slope_repeat | 6 | 1 | 1 | 4 | 48 | 4 | 1 |
| slope_check | 6 | 0 | 5 | 1 | 120 | 0 | 0 |
| Total | 48 | 6 | 14 | 28 | 480 | 12 | 3 |

Las ramas provisionales se habilitaron desde combined. Hubo 11/144 lecturas válidas en sesiones estrictas y 1/336 en provisionales. Solo 3/6 sesiones estrictas tuvieron confirmación y ninguna de las 14 provisionales. Se probaron varias hipótesis por captura. Esta unión de aciertos no es una tasa de éxito de un algoritmo único.

En las tres series de deriva hubo una sola adquisición estricta en 18 reinicios. En las diez referencias provisionales ambos signos desde el nominal obtuvieron 0/230 cada uno. Con ancla temporal previa los tres brazos (fijo y ambas proyecciones) obtuvieron 0/35 cada uno, todos provisionales. La última serie no consiguió otra adquisición estricta para replicar el resultado.

## Frecuencia residual y límites

El bloqueo temprano del prefijo cíclico apareció 9/480 veces y en 2/12 lecturas válidas. La verificación separada de SF0 por CRS fue positiva 12/480 veces y en 0/12 lecturas válidas. El medidor de frecuencia en los símbolos de PBCH no superó su criterio de calidad en ninguna captura. Máximo 0,2938 con umbral 0,36. La mediana bruta de 2006 Hz por prefijo y la de 3921 Hz por sincronización no identifican la frecuencia residual de la celda. No se ejecutaron las ramas que exigían una medida fiable. El control sintético del medidor verifica signo y ambigüedad, sin calibración física.

La evidencia respalda una pérdida por posición de ventana en sesiones concretas. Permanecen abiertas la causa del desplazamiento y las pérdidas restantes. Para separar un error inicial de una deriva sostenida falta comparar en las mismas oportunidades una serie de desplazamientos constantes con la proyección temporal, y repetir con más adquisiciones estrictas. La telemetría omite el contenido MIB y las muestras crudas. El PC audita máscaras e índices y no puede volver a decodificar la señal.

Ver [protocolo](PROTOCOL.md), [reproducción](README.md) y [huellas](SHA256SUMS).

## Cierre ABCD

Astra propuso el diagnóstico, Sol revisó el plan y Luna implementó las variantes. Sol D confirmó de manera independiente la integridad interna de los ocho registros, denominadores, signos, cinco binarios y correspondencia del último con el ELF. En 1977 intentos de rama hubo 16 aciertos en 12 capturas, cuatro ramas con confirmación en tres sesiones y cero errores de ejecución declarados. PASS de integridad. Estabilidad prolongada y causa física pendientes.

Se restauró la aplicación MicroCore con verificación de flash y se comprobaron los nueve módulos cargados. La huella de la salva GPS coincide con la original.
