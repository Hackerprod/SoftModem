# Resultados de recepción pasiva

En 27 respuestas válidas se registraron 1068 ráfagas, 0 errores de captura y 38 detecciones SSS fuertes. En 2181000 kHz hubo 20 en 228 ráfagas repartidas entre seis comandos. Cinco comandos registraron al menos dos coincidencias internas.

| Sintonía en kHz | Ráfagas | SSS fuertes | CFO observado en Hz |
|---|---:|---:|---:|
| 2180980 | 48 | 5 | +41165 |
| 2181000 | 228 | 20 | +20187 a +22023 |
| 2181020 | 144 | 10 | +1430 a +1767 |
| 2181040 | 48 | 3 | −18179 |
| Controles a ±100 y ±500 kHz de 2181000 | 96 | 0 | Sin estimación |
| 1971000, 2111500 y 2191000, incluidas pruebas a +20 kHz | 504 | 0 | Sin estimación |

Al subir la frecuencia del oscilador local, el CFO disminuyó aproximadamente en la misma medida. Las otras tres frecuencias quedaron sin confirmación. Las coincidencias se agrupan dentro de cada comando. Estos datos no demuestran una identidad única entre comandos, alta en red ni tráfico.

## Alcance de la evidencia

Se conservaron en [evidencia](evidencia/) las líneas que empiezan por rx y contienen RX bursts= de serie02, serie04, serie05, desfase y corregida. La primera serie, serie03 y el autotest inicial quedaron sin respuesta y se excluyeron.

En diagnóstico hubo desfase entre comandos y respuestas. Se conservaron solo los fragmentos PROGRESS y SELFTEST. Se contabilizó una sola ejecución por su línea final SELFTEST, con 30 casos, 0 errores y 0 falsos positivos. El caso 40 comenzó a los 40,83 s, después de la espera inicial de 35 s.
