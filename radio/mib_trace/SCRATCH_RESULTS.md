# SCRATCH · Pilotos de referencia y dispersión tras ecualizar

## Comprobación inicial en el ESP32-S3

Se aplicó el [protocolo](SCRATCH_PROTOCOL.md) tras los fallos de reserva de
[SPAN](SPAN_RESULTS.md) y [RESERVE](RESERVE_RESULTS.md). Las tres reservas
de 2.400 bytes tras la adquisición funcionaron en los dos reinicios y se
liberaron en los dos. Cada inspección se cerró y borró en la placa.
La ruta original tomó las decisiones de ambos reinicios. Se compararon los
**345.600 tonos complejos** reconstruidos de 192 observaciones con los
originales, sin diferencias. Coincidieron las 576 rejillas, sin compartir
canal estimado, decisión ni mensajes. Los costes medios netos evitables,
incluida la gestión de memoria, fueron 1,0373 y 1,0379 ms por posición.

Hubo 384 copias Y1 íntegras, 190 de 190 intervalos de dos pasos y ocho
sondeos sin veto. La calibración consiguió una lectura de 16.
En las 174 asignaciones posteriores con estimación, mejoraron juntos
los dos indicadores finales en 114, solo la dispersión en 34, solo
los pilotos en 19 y ninguno en siete. Se reservó la totalidad de las
4.176 referencias de s11 para comprobar su predicción. Estos datos
quedan aparte de la selección.

### Primer intento con el método temporal

En cada columna figura la mediana en aciertos y luego en fallos de
la primera lectura, sin combinación. Las oportunidades sin asignación
se muestran aparte. T es coherencia entre estimación y pilotos, mayor
es mejor. D cuantifica la dispersión de las magnitudes de las componentes
I y Q tras ecualizar, menor es mejor. D no comprueba el signo ni equivale
al error vectorial respecto a símbolos conocidos.

| Sesión | Acierto / fallo / sin asignación | T01 | D0 | T23 | D1 | T11 | D11 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 15 / 5 / 2 | 0,4742 y 0,4099 | 0,3617 y 0,4538 | 0,5797 y 0,5477 | 0,3492 y 0,4156 | 0,5859 y 0,4793 | 0,3542 y 0,3872 |
| 2 | 15 / 7 / 0 | 0,4022 y 0,3901 | 0,3563 y 0,4385 | 0,6925 y 0,6939 | 0,3629 y 0,4464 | 0,5678 y 0,3938 | 0,3458 y 0,4581 |
| Total | 30 / 12 / 2 | 0,4437 y 0,3926 | 0,3597 y 0,4388 | 0,6281 y 0,6544 | 0,3492 y 0,436 | 0,5712 y 0,4224 | 0,3505 y 0,4324 |

### Comparación por sesión

Los deltas son medianas de B menos A aplicados a cada asignación fiable
en la misma captura, incluidas las fallidas. Las tres columnas con dos
recuentos presentan A y luego B, cada cual con 22 parejas por sesión.
Solo el método previsto antes de conocer el resultado entrega una
decisión. Cada pareja ofrece dos oportunidades y cuenta una vez si hay
alguna válida. Las primeras lecturas no usan datos combinados.

| Sesión | Asignaciones | ΔD0 | ΔD1 | ΔT01 | ΔT23 | ΔT11 | ΔD11 | Primeras | Parejas | Válidas | Saltos |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 86 | −0,0216 | −0,0391 | +0,14215 | +0,09005 | +0,0511 | −0,0425 | 7 y 15 | 19 y 22 | 20 y 36 | 0 |
| 2 | 88 | −0,02465 | −0,0343 | +0,12375 | +0,0585 | +0,04705 | −0,03875 | 3 y 15 | 18 y 22 | 18 y 30 | 0 |
| Total o mediana | 174 | −0,02255 | −0,0365 | +0,13115 | +0,0745 | +0,04825 | −0,0398 | 10 y 30 | 37 y 44 | 38 y 66 | 0 |

La sincronización, los controles de subtrama, la verificación del CRC
y la lectura de estructura permanecieron activos. El programa de
recepción pasiva usa la misma procedencia que [SPAN](SPAN_PROTOCOL.md).
No almacena las muestras, la ubicación ni las credenciales en el
informe. Las capturas de este ensayo se hicieron sobre la placa.

## Selección independiente de ocho reinicios

**FAIL.** De ocho intentos, uno incompleto. Siete sesiones tuvieron
todos los registros finales, 1.344 paquetes Y1 válidos, 672 inspecciones
por hipótesis de subtrama, 665 intervalos de dos pasos, 13 lecturas
estrictas de 56 en calibración. Los controles de esas siete pasaron.
Se mantiene el denominador previsto de 176 parejas por método, con
22 por método sin validación completa. La mejora en las siete sesiones
con registros completos fue de 46 parejas. No se ejecutó SCRATCHHOLD.

| Sesión | Asignaciones | ΔD0 | ΔD1 | ΔT01 | ΔT23 | ΔT11 | ΔD11 | Primeras | Parejas | Válidas | Saltos |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 86 | −0,03745 | −0,0454 | +0,12855 | +0,03695 | +0,05085 | −0,04935 | 3 y 14 | 17 y 22 | 18 y 34 | 0 |
| 2 | 82 | −0,03185 | −0,04015 | +0,14185 | +0,0297 | +0,0761 | −0,04205 | 3 y 12 | 8 y 22 | 9 y 27 | 0 |
| 3 | 86 | −0,0447 | −0,0705 | +0,12465 | +0,0826 | +0,0789 | −0,07625 | 3 y 20 | 19 y 22 | 21 y 39 | 0 |
| 4 | 80 | −0,0249 | −0,0419 | +0,12255 | +0,0193 | +0,0747 | −0,03235 | 1 y 9 | 8 y 19 | 8 y 25 | 0 |
| 5 | 85 | −0,0217 | −0,0415 | +0,1294 | +0,0749 | +0,061 | −0,0402 | 0 y 12 | 14 y 21 | 14 y 29 | 0 |
| 6 | MASK inválido, solo diagnóstico |
| 7 | 86 | −0,0399 | −0,0478 | +0,1113 | +0,0739 | +0,0457 | −0,04745 | 6 y 20 | 19 y 22 | 21 y 39 | 0 |
| 8 | 87 | −0,0272 | −0,0409 | +0,1545 | +0,0078 | +0,0559 | −0,0497 | 2 y 15 | 19 y 22 | 19 y 36 | 0 |
| Total o mediana | 592 | −0,03135 | −0,04755 | +0,1295 | +0,04595 | +0,06345 | −0,04965 | 18 y 102 | 104 y 150 | 110 y 229 | 0 |

### Primeras lecturas del método temporal

| Sesión | Acierto / fallo / sin asignación | T01 | D0 | T23 | D1 | T11 | D11 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 14 / 8 / 0 | 0,3824 y 0,4657 | 0,3841 y 0,4247 | 0,6203 y 0,5896 | 0,3591 y 0,4124 | 0,5219 y 0,5125 | 0,3456 y 0,3938 |
| 2 | 12 / 10 / 0 | 0,3923 y 0,4243 | 0,3829 y 0,4089 | 0,6015 y 0,6234 | 0,3654 y 0,4103 | 0,5196 y 0,4696 | 0,3785 y 0,39 |
| 3 | 20 / 2 / 0 | 0,5341 y 0,5734 | 0,3809 y 0,4143 | 0,6737 y 0,614 | 0,3478 y 0,3947 | 0,6179 y 0,5481 | 0,3396 y 0,3904 |
| 4 | 9 / 12 / 1 | 0,455 y 0,4389 | 0,3941 y 0,4283 | 0,5944 y 0,5948 | 0,3648 y 0,4349 | 0,4527 y 0,4876 | 0,3685 y 0,4369 |
| 5 | 12 / 9 / 1 | 0,5653 y 0,4721 | 0,3886 y 0,4249 | 0,6056 y 0,5682 | 0,3699 y 0,4033 | 0,5383 y 0,4705 | 0,3686 y 0,4166 |
| 7 | 20 / 2 / 0 | 0,4889 y 0,5699 | 0,3824 y 0,3859 | 0,7007 y 0,6729 | 0,3528 y 0,4019 | 0,4544 y 0,4162 | 0,3448 y 0,3972 |
| 8 | 15 / 7 / 0 | 0,4815 y 0,507 | 0,3721 y 0,3899 | 0,6765 y 0,5561 | 0,353 y 0,4059 | 0,487 y 0,5262 | 0,3606 y 0,4097 |
| Total | 102 / 50 / 2 | 0,4781 y 0,4782 | 0,3838 y 0,4158 | 0,6451 y 0,5997 | 0,3564 y 0,4103 | 0,5261 y 0,4876 | 0,354 y 0,4102 |

Sobre las 592 asignaciones medidas tras calibración, T11 y D11 mejoraron
juntas en 401. En las primeras decisiones de B, se pudieron emparejar
633 aciertos y fallos de la misma sesión, fase, versión de redundancia,
asignación y CFI. Las comparaciones comparten observaciones. Se cuentan
medios puntos en empates. La dispersión ordenó mejor que los pilotos
en las tres zonas. El recuento de reinicios favorables usa como umbral
descriptivo el mismo 60 % de [la comparación anterior](PILOT_FOLLOWUP.md).

| Zona | Pilotos | Dispersión | Reinicios favorables T y D | Cuando discrepan, aciertos T y D |
|---|---:|---:|---:|---:|
| T01 y D0 | 284/633 | 479/633 | 1 y 6 de 7 | 59 y 254 |
| T23 y D1 | 349/633 | 518/633 | 2 y 7 de 7 | 73 y 242 |
| T11 y D11 | 365/633 | 498,5/633 | 5 y 7 de 7 | 82 y 216 |

La fase importa. En fase inicial 0 hubo 66 aciertos, 21 fallos y una
ausencia en B, con D1 mediana 0,3555 en aciertos y 0,4033 en fallos.
En fase inicial 2 fueron 36, 29 y una ausencia, con D1 de 0,3622
y 0,4162. Las fases se alternaron por reinicio. Estos resultados
no aíslan la contribución del entorno a la diferencia de fases.

### Registro parcial y validación independiente

En el sexto reinicio falló el formato de la línea MASK del enlace serie.
Faltan MASK, FULL, SI y MIB. El lector rechaza el formato antes de
comprobar las claves. Al no guardar la línea original no se conoce la
causa. El recuento separado de los 192 paquetes Y1 íntegros da 95
intervalos, 86 asignaciones y 41 aceptadas en 96 posiciones. Tras
calibración hay 80 asignaciones medidas, 15 frente a 19 parejas
y 3 frente a 13 primeras. T23 empeora 0,00725. Se excluye de la
selección con registro de fallo. Ninguna sesión sustituye a otra.

Sol D regeneró ambos C, comprobó ELF, imagen y JSON, reconstruyó por
separado los paquetes y sus CRC y confirmó el fallo de selección.
En el diagnóstico de las ocho sesiones se verificaron los 1.536 paquetes
y 760 intervalos de dos pasos, 39,999704 a 40,000004 ms, tres intervalos
un ciclo por encima de 40 ms. La consulta de Monogoto de las dos ventanas
dio cero eventos y cero bytes. Solo hubo recepción de difusión pública.

~~~powershell
python -B scratch_metrics.py scratchcheck.json
python -B scratch_metrics.py scratch.json
python -B scratch_pairs.py scratch.json
~~~

El segundo comando devuelve 2 porque la cobertura está incompleta.
