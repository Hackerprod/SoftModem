# Fase de captura y continuidad de SIB1 en ESP32-S3

El ensayo mide recepción pasiva de información pública LTE en la placa.
Cada serie conserva los reinicios fallidos en el denominador. Los resultados
de distintas series dependen del momento y de la adquisición. Las tasas entre
series no son comparaciones emparejadas.

| Ensayo | Evidencia física | Dictamen |
|---|---|---|
| [Fase de trama](PHASE_RESULTS.md) | 256/256 capturas. Fases 0/4 con 7/128 mensajes y 2/6 con 4/128. Las 217 asignaciones respetaron la versión de redundancia esperada. | 2/8 victorias. Sin fase ganadora. |
| [Anticipación](FINE_RESULTS.md) | 576/768 capturas. 8 µs obtuvo 2/384 y 20 µs obtuvo 9/384. Los 570 intervalos medidos estuvieron entre 39,9877 y 40,0121 ms. | 2/8 victorias. Sin recorte aparente en los extremos. |
| [Combinación por parejas](PAIRSIB_RESULTS.md) | 672/768 capturas. 14/192 ventanas válidas en control frente a 35/192 con combinación habilitada. 28 éxitos en 124 sumas efectivas. | 3/8 victorias. Solo un reinicio cubrió los doce bloques con racha de fallos de ocho o menos. |
| [Giro entre pilotos](ROTATION_RESULTS.md) | 224/256 capturas. Mismas 204 asignaciones. 37/256 mensajes del control y 29/256 corregidos. 19 comunes coincidentes, 18 exclusivos del control y 10 de la corrección. | 3/8 victorias. Coste doble, 184 de 217 intervalos a 80 ms nominales. |

La selección requería al menos 5/8 victorias y 10 puntos porcentuales de
ventaja. Ninguna variante cumplió ambos requisitos. En el ensayo de giro,
el primer reinicio confirmó el MIB ocho veces, pero fallaron las dos
comprobaciones iniciales a 40 MS/s. Eso impidió iniciar las capturas de SIB1.
La concordancia del contenido se midió en memoria y solo se guardó el indicador.

## Exploración de continuidad

[Protocolo](SUSTAIN_PROTOCOL.md) · [Contadores](sustain.json)

Cuatro reinicios con combinación habilitada en todas las parejas compatibles.
Cada uno cubre 96 oportunidades, con 3,8 segundos entre la primera y la última
si conserva la cadencia. Para aprobar se exigen las cuatro series completas
con 95 intervalos de dos pasos, los 12 bloques fijos de ocho con mensaje
válido y una racha máxima de ocho fallos incluidos los extremos.
Las ventanas deslizantes se informan aparte. Se separan las fases por
reinicio, por lo que sus diferencias también pueden deberse al momento.

| Reinicio | Fase | Asignaciones | Sumas efectivas | Mensajes válidos | Bloques /12 | Deslizantes /89 | Racha sin mensaje |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | 0/4 | 90 | 42 | 0 | 0 | 0 | 96 |
| 2 | 2/6 | 92 | 44 | 16 | 8 | 62 | 28 |
| 3 | 0/4 | 90 | 42 | 0 | 0 | 0 | 96 |
| 4 | 2/6 | 92 | 44 | 4 | 3 | 14 | 46 |

Se observaron 384/384 capturas y 380/380 intervalos nominales de dos
pasos. El reloj del receptor midió entre 39,9997375 y 40,0000125 ms.
Hubo 364 asignaciones y 344 fallos de CRC, sin vetos del control SF6.
Los 20 mensajes válidos aparecieron tras combinar. Cubrieron 20/192
parejas y 76/356 ventanas deslizantes. **Continuidad 0/4**.

En esta serie las fases 0/4 produjeron 0/84 sumas exitosas y 2/6
produjeron 20/88. En la comparación anterior, entre las sumas efectivas,
0/4 obtuvo 14/83 y 2/6 obtuvo 14/41. Esos denominadores son condicionales.
No se puede descartar la fase 0/4. El contraste posterior alternó
ambas fases por bloques de parejas completas dentro de una misma adquisición.
Se contabilizó aparte el coste de transición de fase y se verificaron
las versiones de redundancia de cada pareja.

## Reproducción y límites

Desde este directorio, ejecutar con Python los comandos siguientes.

~~~text
python -B rotation_host.py rotation.json
python -B rotation_metrics.py rotation.json
python -B sustain_host.py sustain.json
python -B sustain_metrics.py sustain.json
~~~

El último devuelve 2 si falla la continuidad. El éxito del recolector
indica integridad. Cada generador make_<serie>.py usa dual.c y dual-dl.c
de D:/SkynetScratch/rxpair. Se regeneraron y compararon los dos fuentes
de las seis imágenes con la copia de compilación. Se verificaron las
huellas de ELF en BIN, de BIN en JSON y las salvas del GPS y MicroCore.
La placa quedó con crossmix.bin verificada en 0x10000, en modo experimental
de recepción. Sin transmisiones, registro celular ni perfiles de abonado.

## Comparación cruzada dentro de la misma adquisición

[Protocolo](CROSSMIX_PROTOCOL.md) · [Contadores](crossmix.json) · [Análisis](crossmix_metrics.py)

Se ejecutó el contraste pendiente. Cada sesión alternó los bloques ABBA
o BAAB, con 24 capturas por bloque. Una pareja válida contiene al menos
un mensaje SIB1 aceptado. Cada fase tuvo 24 parejas por sesión.

| Reinicio | Parejas 0/4 | Parejas 2/6 | Ventanas móviles de ocho cubiertas en las 48 capturas centrales |
|---|---:|---:|---:|
| 1 | 18 | 18 | 41/41 |
| 2 | 3 | 8 | 24/41 |
| 3 | 23 | 23 | 41/41 |
| 4 | 6 | 5 | 24/41 |
| 5 | 21 | 22 | 41/41 |
| 6 | 0 | 0 | 0/41 |
| 7 | 2 | 3 | 14/41 |
| 8 | 16 | 15 | 41/41 |

Las fases 0/4 y 2/6 cubrieron 89 y 94 de 192 parejas respectivamente.
Hubo 103 y 102 mensajes válidos, con 58 de 145 sumas y 63 de 137 sumas
exitosas. La primera pareja tras cambiar de fase aportó 4/8 y 5/8 aciertos.
La ventaja de 2/6 fue de 2,60 puntos porcentuales con tres victorias,
dos derrotas y tres empates. No se alcanzó el umbral de selección.

Se completaron 768 capturas y 744 intervalos normales de 39,999729 a
40,000009 ms, más ocho cambios de 60 ms y ocho de 100 ms previstos.
Sol D confirmó la integridad y rechazó la selección. Sin vetos SF6. Las 48 capturas centrales abarcaron 1,88 s por sesión.
La cobertura móvil completa en cuatro de ocho tramos es descriptiva.
No demuestra estabilidad durante una sesión prolongada. La variación
entre reinicios fue mayor que la ventaja agregada de elegir una fase.

La siguiente medición útil es comparar la calidad de los pilotos y la
dispersión de los símbolos de datos tras ecualización entre tramos con
y sin CRC válido, manteniendo fase, asignación y cadencia comparables.
No se ha identificado la causa física.

Para reproducir el desglose ejecutar python -B crossmix_host.py crossmix.json
y python -B crossmix_metrics.py crossmix.json.

