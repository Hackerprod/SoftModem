# ESP32-S3 · Coste de recuperación de SIB1

Ensayos ABCD de recepción pasiva. [Protocolo y criterios](COST_PROTOCOL.md) y [datos anteriores](GAP_RESULTS.md). Astra propuso las pruebas, Sol revisó el plan y Luna implementó los cambios de cálculo. Todos los reinicios se incluyen, incluso si no comenzó la captura de información de sistema. No hay acceso al operador, emisiones, credenciales, muestras ni mensajes guardados.

## Por qué se agota el decodificador

Los 149 fallos anteriores conservan contadores, no decisiones por llamada. De ellos, 118 carecieron de recorte numérico de LLR. No se les puede atribuir una causa retrospectiva. Se observó una muestra nueva bajo los mismos criterios de control.

En las dos series cost se completaron 18 reinicios y 204/204 capturas programadas. B6 no programó SI. De 192 asignaciones, 17 pasaron CRC y UPER. Los 175 agotados procesaron todas las observaciones previstas. Sin símbolos parciales detectados, valores no finitos ni fallos previos. En 138 no hubo recorte. Para comprobar si la salida se estancaba, se compararon decisiones completas consecutivas del mismo decodificador constituyente, incluido el CRC. La copia de trabajo se borró en la placa.

- Cambió al menos el 12,5 % de los bits en 171/175 pares 2–4, 172/175 pares 4–6 y 171/175 pares 6–8. En ningún par de los agotados se repitió exactamente la decisión. Esto describe falta de convergencia durante las ocho llamadas. No separa ruido, errores de canal, frecuencia residual ni una asignación errónea.
- Cortar tras la primera distancia alta en 4 o 6 ahorraría un 41,24 % y un 41,73 % de ciclos turbo en A y B. Es una estimación de llamadas evitadas menos trabajo de decisión, incluyendo la inicialización en el denominador. Los relojes de instrumentación y las ramas del bucle no son una medición aislada del tiempo de CPU. A solo tuvo rescates en un reinicio. En B8 se habría perdido un mensaje válido en la octava llamada. Un tope de seis perdería tres de los 17. **FAIL. Se mantuvieron las ocho llamadas.**
- Por intento, la lectura ordinaria SI duró 14,46 y 15,37 ms. Dentro de ella, turbo empleó 3,86 y 4,27 ms. Las comprobaciones adicionales de máscara consumieron 25,64 y 25,65 ms. El tiempo de inspect_capture fue 41,85 y 42,78 ms. Con el reloj a 240 MHz se midió tiempo transcurrido, incluidas interrupciones.
- Se saltaron 420 y 360 intervalos de la rejilla de 20 ms en 99 y 88 transiciones respectivamente. Se cuenta entre dos programaciones, nunca antes de la primera o tras la última. No equivale a mensajes perdidos comprobados.

## Reutilización de cálculos de CFI

Se comparte la transformación FFT y la estimación de canal entre los tres valores candidatos de CFI para cada subtrama. Las listas REG, secuencias y búsquedas de asignación siguen separadas. El control con SF6 usa la misma captura SF5 bajo otra hipótesis. No se comparte estimación de canal entre ambas. No se ajustaron los criterios de aceptación.

**PASS de equivalencia en lo medido.** En cada serie se ejecutaron 54 pares en orden original–compartido y 54 en sentido inverso. Los tiempos se acumularon por ruta, sin separar por orden. La comprobación se hizo sobre las dos máscaras completas de las mismas capturas. Cero discrepancias, errores, retornos a la ruta de reserva o positivos en el control negativo. Los 215 positivos fueron CFI 1. B8 tuvo una máscara vacía coincidente. No se demuestra equivalencia para CFI 2 o 3 en otras celdas.

| Serie | Pares | Tiempo original por par | Compartido | Ahorro de máscara |
|---|---:|---:|---:|---:|
| A | 108 | 25,695 ms | 20,825 ms | 18,95 % |
| B | 108 | 25,730 ms | 20,867 ms | 18,90 % |

La lectura ordinaria SI se ejecutó una sola vez antes de cada par. En el contraste el trabajo completo consumió 63,45 ms de media porque se ejecutaron ambas rutas. Hubo 1.138 saltos en 198 transiciones. La regla virtual de corte habría perdido otros tres SIB1. La versión rápida sigue ejecutando hasta ocho llamadas, con el mismo control CRC y UPER.

**PASS de ejecución en placa.** Sol D comprobó imágenes, ELF y contadores de las cinco series. Con batch_only hubo 84/84 capturas programadas, 84 inferencias CFI 1, control vacío, sin errores ni retornos a la ruta de reserva. De 82 asignaciones, 12 superaron CRC y UPER, siete tras la cuarta llamada y dos en la séptima. En los reinicios 1 y 5 hubo confirmación PBCH y cero aciertos en el sondeo independiente hits40 requerido antes de SI, igual que en cost B6.

Trabajo medio 38,07 ms frente a 42,29 ms en las series cost. La diferencia de 4,21 ms es descriptiva, con distintas condiciones de recepción. Las máscaras ocuparon 20,95 ms en la ejecución sin ruta original. Los saltos de rejilla fueron 323/77 (4,19 por transición) frente a 780/187 (4,17). No se demuestra mayor cadencia. Queda medir el tiempo fuera de inspect_capture, en particular las dos comprobaciones de sincronización y el coste de volver a programar la captura.

**Balance.** En 45 reinicios se programaron 504 oportunidades, hubo 480 asignaciones y 49 mensajes válidos. De 431 agotados, 414 aún cambiaban al menos un octavo de sus bits entre las llamadas 6 y 8. En 341 agotados no se registró recorte. Es un diagnóstico de la salida del algoritmo, sin identificar qué degradación física produjo esas entradas. Ningún voto PCFICH individual fue aceptado. La inferencia interna dio CFI 1 en 499/504. La imagen optimizada es batch_only.bin, sin corte anticipado.

## Reproducción

Usar el árbol y las versiones del [ensayo anterior](FULL_RESULTS.md). La ruta fuente de referencia es components/lte_phy/dl_rar.c de NoModem y se conserva la licencia AGPL. Con ESP-IDF 5.5.3, ejecutar rebuild_cost.ps1 -Repo <repo> -Stage <carpeta nueva> para cost, añadir -Batch paired para batch o -Batch only para batch_only. Conservar el nombre base de imagen y el sufijo de serie. El modo Active de corte temprano queda descartado para uso habitual. Auditar sin optimizaciones de Python.

~~~text
python -B audit_cost.py cost_a.json cost_b.json
python -B audit_batch.py batch_a.json batch_b.json batch_only_a.json
python -B report_cost.py
~~~

## Detalle por serie y reinicio

Altos24, Altos46 y Altos68 indican decisiones con distancia alta entre esas llamadas en bloques agotados. Recortados cuenta agotados con al menos un LLR recortado. Enlaces cuenta transiciones entre programaciones. Corte4 y Perdidos son simulaciones. Los tiempos son medias por intento. Trabajo incluye las dos rutas durante el contraste emparejado. El guion indica que no se ejecutó esa ruta.

| Serie | Intentos | Asignaciones | UPER | Agotados | Altos24 | Altos46 | Altos68 | Recortados | Saltos | Enlaces |
|---|---|---|---|---|---|---|---|---|---|---|
| cost_a | 108 | 98 | 10 | 88 | 86 | 88 | 87 | 21 | 420 | 99 |
| cost_b | 96 | 94 | 7 | 87 | 85 | 84 | 84 | 16 | 360 | 88 |
| batch_a | 108 | 106 | 14 | 92 | 84 | 85 | 86 | 21 | 566 | 99 |
| batch_b | 108 | 100 | 6 | 94 | 94 | 93 | 93 | 19 | 572 | 99 |
| batch_only_a | 84 | 82 | 12 | 70 | 60 | 64 | 64 | 13 | 323 | 77 |

| Serie | Reinicio | Programadas | Saltos | Asignaciones | Tempranos | Rescates | Agotados | Corte4 | Perdidos | Original_ms | Compartida_ms | Trabajo_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cost_a | 1 | 12 | 49 | 12 | 0 | 0 | 12 | 12 | 0 | 25.551 | - | 42.78 |
| cost_a | 2 | 12 | 40 | 10 | 0 | 0 | 10 | 10 | 0 | 25.513 | - | 41.206 |
| cost_a | 3 | 12 | 46 | 12 | 2 | 2 | 8 | 8 | 0 | 25.823 | - | 42.89 |
| cost_a | 4 | 12 | 54 | 11 | 0 | 0 | 11 | 11 | 0 | 25.668 | - | 42.167 |
| cost_a | 5 | 12 | 49 | 11 | 3 | 0 | 8 | 8 | 0 | 25.494 | - | 41.367 |
| cost_a | 6 | 12 | 49 | 11 | 0 | 0 | 11 | 11 | 0 | 25.51 | - | 41.993 |
| cost_a | 7 | 12 | 49 | 12 | 0 | 0 | 12 | 12 | 0 | 25.583 | - | 42.97 |
| cost_a | 8 | 12 | 43 | 12 | 3 | 0 | 9 | 7 | 0 | 25.593 | - | 42.505 |
| cost_a | 9 | 12 | 41 | 7 | 0 | 0 | 7 | 7 | 0 | 25.997 | - | 38.788 |
| cost_b | 1 | 12 | 46 | 12 | 0 | 0 | 12 | 12 | 0 | 25.628 | - | 42.985 |
| cost_b | 2 | 12 | 39 | 12 | 0 | 0 | 12 | 12 | 0 | 25.781 | - | 43.273 |
| cost_b | 3 | 12 | 45 | 12 | 3 | 2 | 7 | 5 | 0 | 25.618 | - | 42.418 |
| cost_b | 4 | 12 | 45 | 11 | 0 | 0 | 11 | 11 | 0 | 25.619 | - | 42.146 |
| cost_b | 5 | 12 | 54 | 12 | 0 | 0 | 12 | 12 | 0 | 25.632 | - | 43.012 |
| cost_b | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - | - | - |
| cost_b | 7 | 12 | 46 | 11 | 0 | 0 | 11 | 11 | 0 | 25.729 | - | 42.467 |
| cost_b | 8 | 12 | 34 | 12 | 1 | 1 | 10 | 11 | 1 | 25.546 | - | 42.792 |
| cost_b | 9 | 12 | 51 | 12 | 0 | 0 | 12 | 12 | 0 | 25.63 | - | 43.106 |
| batch_a | 1 | 12 | 65 | 12 | 2 | 0 | 10 | 10 | 0 | 25.819 | 20.955 | 63.924 |
| batch_a | 2 | 12 | 63 | 12 | 4 | 0 | 8 | 6 | 0 | 25.819 | 20.947 | 63.706 |
| batch_a | 3 | 12 | 62 | 12 | 1 | 0 | 11 | 9 | 0 | 25.787 | 20.915 | 64.071 |
| batch_a | 4 | 12 | 68 | 12 | 2 | 3 | 7 | 5 | 1 | 25.495 | 20.63 | 63.098 |
| batch_a | 5 | 12 | 51 | 12 | 0 | 0 | 12 | 12 | 0 | 25.585 | 20.699 | 63.764 |
| batch_a | 6 | 12 | 78 | 11 | 1 | 0 | 10 | 9 | 0 | 25.7 | 20.842 | 62.974 |
| batch_a | 7 | 12 | 60 | 12 | 0 | 0 | 12 | 12 | 0 | 25.798 | 20.921 | 64.323 |
| batch_a | 8 | 12 | 58 | 12 | 0 | 1 | 11 | 11 | 0 | 25.644 | 20.766 | 63.879 |
| batch_a | 9 | 12 | 61 | 11 | 0 | 0 | 11 | 11 | 0 | 25.608 | 20.747 | 62.937 |
| batch_b | 1 | 12 | 78 | 12 | 0 | 1 | 11 | 11 | 0 | 25.643 | 20.776 | 63.804 |
| batch_b | 2 | 12 | 66 | 9 | 3 | 1 | 5 | 6 | 1 | 25.538 | 20.701 | 60.601 |
| batch_b | 3 | 12 | 63 | 10 | 0 | 0 | 10 | 10 | 0 | 25.979 | 21.125 | 63.105 |
| batch_b | 4 | 12 | 56 | 12 | 0 | 1 | 11 | 12 | 1 | 25.616 | 20.748 | 63.761 |
| batch_b | 5 | 12 | 66 | 12 | 0 | 0 | 12 | 12 | 0 | 25.79 | 20.916 | 64.292 |
| batch_b | 6 | 12 | 58 | 12 | 0 | 0 | 12 | 12 | 0 | 25.804 | 20.927 | 64.311 |
| batch_b | 7 | 12 | 59 | 12 | 0 | 0 | 12 | 12 | 0 | 25.679 | 20.803 | 63.965 |
| batch_b | 8 | 12 | 65 | 10 | 0 | 0 | 10 | 10 | 0 | 25.799 | 20.945 | 62.286 |
| batch_b | 9 | 12 | 61 | 11 | 0 | 0 | 11 | 11 | 0 | 25.725 | 20.864 | 63.222 |
| batch_only_a | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - | - | - |
| batch_only_a | 2 | 12 | 41 | 12 | 2 | 0 | 10 | 8 | 0 | - | 20.935 | 38.166 |
| batch_only_a | 3 | 12 | 49 | 12 | 0 | 0 | 12 | 12 | 0 | - | 20.831 | 38.254 |
| batch_only_a | 4 | 12 | 41 | 10 | 0 | 0 | 10 | 10 | 0 | - | 20.976 | 36.807 |
| batch_only_a | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - | - | - |
| batch_only_a | 6 | 12 | 53 | 12 | 1 | 1 | 10 | 7 | 0 | - | 21.019 | 38.43 |
| batch_only_a | 7 | 12 | 45 | 12 | 1 | 0 | 11 | 9 | 0 | - | 21.06 | 38.475 |
| batch_only_a | 8 | 12 | 45 | 12 | 0 | 3 | 9 | 8 | 0 | - | 21.026 | 38.405 |
| batch_only_a | 9 | 12 | 49 | 12 | 1 | 3 | 8 | 6 | 0 | - | 20.829 | 37.967 |
