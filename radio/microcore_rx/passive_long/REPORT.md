# SKYNET SoftModem · Recepción pasiva durante 180 s

**PASS para la mejora descriptiva frente al control fijo. FAIL para la continuidad.** El predictor adaptativo confirmó más ventanas en las tres sesiones adquiridas. Ninguno de los dos confirmó PBCH al segundo 180. La última sesión conservó referencias de reloj hasta el segundo 178 y aun así perdió la confirmación desde el segundo 100 en el plan principal. Corregir el reloj por sí solo no garantiza la decodificación.

## Diseño y trazabilidad

Astra propuso, Sol revisó, Luna implementó la medición y Sol auditó. [Protocolo previo](protocol.md) y [plan con 12 huellas](protocol.json). Serie nueva ABBA independiente de la selección de variantes, en una sola placa y una sola tanda, sin reemplazos. A = 2165,000 MHz y B = 2165,040 MHz. Seis rondas máximas, adquisición SF0, semilla fija −9100 ppb frente a predicción adaptativa con el mismo CFO residual fijo. Tres segmentos consecutivos de 60 s por adquisición, sin reiniciar el estimador. Se usó lte_long porque la variante de recuperación SF5 no cubría los tres segmentos. Esta serie no compara SF0 con SF5.

## ESP32-S3 físico

| Intento | Ráfagas / PSS | Adquisición | REF aceptadas | Máx. racha sin aceptar | Último hueco (s) | PBCH fijo / adaptativo de 36 | Hitos fijo / adaptativo (s) |
|---|---|---|---|---|---|---|---|
| 01 A | 72 / 15 | Falló | — | — | — | — | — |
| 02 B | 27 / 5 | Sí | 49/72 | 12 | 31,34 | 17 / 28 | 60 / 60 y 120 |
| 03 B | 20 / 2 | Sí | 52/72 | 6 | 17 | 0 / 8 | ninguno / ninguno |
| 04 A | 38 / 3 | Sí | 63/72 | 3 | 2 | 0 / 5 | ninguno / ninguno |

Adquisición 3/4, A 1/2 y B 2/2. Cero fallos técnicos. El primer intento cuenta para adquisición y carece de ventanas de seguimiento. Las tres sesiones entregaron 216 referencias, 108 ventanas de cinco segundos, 864 buffers y 432 registros ARM. Se aceptaron 164 referencias y quedaron 52 sin confirmar. Sin LATE, DROP, errores ni positivos en los controles negativos. No se suprimieron referencias en hardware.

El plan principal cap1 centra las capturas según el adaptativo. cap0 las centra según el fijo. Ambos predictores evalúan los mismos cuatro buffers dentro de cada plan. Confirmar exige al menos dos lecturas válidas, coherencia entre bloques, CRC iguales en número a las válidas, configuración admitida y confirmación del firmware. Una ventana completa exige cero rechazos en ambos predictores.

| Plan y cobertura | 02 B fijo/adapt. | 03 B fijo/adapt. | 04 A fijo/adapt. | Total fijo/adapt. | Diferencia media por sesión |
|---|---|---|---|---|---|
| cap1 todas | 17/28 de 36 | 0/8 de 36 | 0/5 de 36 | 17/41 de 108 | +22,22 pp |
| cap1 completas | 17/28 de 36 | 0/4 de 20 | 0/2 de 7 | 17/34 de 63 | +26,38 pp |
| cap0 todas | 18/29 de 36 | 0/4 de 36 | 0/3 de 36 | 18/36 de 108 | +16,67 pp |
| cap0 completas | 18/29 de 35 | 0/4 de 19 | 0/3 de 7 | 18/36 de 61 | +31,78 pp |

En cap1 hubo 45 ventanas parciales con 180 rechazos del fijo y 0 del adaptativo, con 0 y 7 confirmaciones respectivamente. En cap0 hubo 47 parciales con 0 y 188 rechazos y ninguna confirmación. Los rechazos no se cuentan como empates. Las ventanas completas favorecieron al adaptativo por 17 a 0 y 18 a 0 en las discordantes. Las diferencias medias dan igual peso a cada sesión. Las ventanas consecutivas están correlacionadas y la sesión 04 solo aportó siete completas por plan. La ventaja cumple el criterio descriptivo predefinido en ambas coberturas y planes sin perder hitos del fijo. No se infiere significación poblacional.

Continuidad al confirmar en 60, 120 y 180 s en la misma rama cap1, 0/3 para ambos. En 02 el adaptativo perdió confirmación en 145 sin retorno. En 03 recuperó seis veces tras 35, 25, 10, 20, 10 y 10 s y perdió en 165 sin retorno. En 04 recuperó cuatro veces tras 10, 5, 30 y 15 s y perdió en 100 sin retorno. El fijo recuperó una vez en 02 y nunca confirmó en 03 ni 04. Los periodos abiertos se censuran al cierre. [Resultados completos](results.json) incluye ambas ramas y todas las rachas.

## Simulación aislada de PC

[16 escenarios](simulation.json) con observaciones ideales en adapt_clock.h, ambos signos, con y sin retirar 24 referencias entre 60 y 120 s. Última referencia antes del hueco en 58, primera posterior en 121. Reconvergencia exige dos errores consecutivos inferiores a 2 µs en valor absoluto antes de actualizar. Los resultados fueron simétricos.

| Cambio absoluto | Sin supresión, aceptación y precisión desde 121 | Con supresión, aceptación y precisión |
|---|---|---|
| 0 ppm | 121 y 123 s | 121 y 123 s |
| 1 ppm | 121 y 123 s | 121 y 158 s |
| 2,5 ppm | 121 y 123 s | 121 s, sin reconvergencia hasta 178 |
| 4 ppm | Ninguna | Ninguna |

La prueba mide el estimador. No demuestra readquisición por radio. El fallo de 4 ppm sucede también sin retirar referencias.

## Reproducción y procedencia

Desde esta carpeta con Python y pyserial, ejecutar `python -B evaluate.py` sobre [el manifiesto](manifest.json) y sus registros locales. Ejecutar `python -B simulate.py` en un entorno MSVC o con cc. No repetir capture.py sobre esta tanda. SHA-256 del manifiesto `37d3228d01452bb1924ac1d0f1aaf88214a85969f257dc3015087219370a98b1`. El protocolo precede a las mediciones. El evaluador y los generadores posteriores no forman parte de sus 12 huellas.

[Inventario y licencias](../passive_validation/PROVENANCE.md). Referencia conceptual de srsRAN 4G 9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a, ue_sync.c 612–679, ue_sync.h y sync.c 701–710, AGPL-3.0-or-later. lte_long.c invoca sm_long_v1. prepare_long.py extiende adaptive.inc y el estimador local de mediana de pendientes de adapt_clock.h. No se incorporaron unidades nuevas de srsRAN. La base de NoModem c47d28d62d4e1b0a96826e987c8fd857d81acecb contiene 22 cabeceras idénticas a srsRAN cc8f48a78464c4f1ac70201073279296caa827fd (AGPL-3.0) y puertos modificados crc.c y sequence.c (AGPL-3.0-or-later) sin revisión original exacta verificada.

MicroCore sin cambios, mismo arranque 60e28de8, nueve módulos. Huellas locales de la aplicación y la salva GPS conservadas. No constituyen atestación remota. Sin transmisión, registro en redes ni credenciales. No se publicaron capturas.

**Propuesta pendiente de Dot**. Comparar ventanas con referencias aceptadas y PBCH ausente frente a ventanas confirmadas con cobertura equivalente, empezando por 04 A. Separar pérdidas por rechazo de muestras y por decodificación antes de cambiar el estimador. No se inició esa fase.
