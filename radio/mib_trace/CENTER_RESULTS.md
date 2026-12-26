# Recentrado dinámico de la ventana de captura del MIB

[Protocolo](CENTER_PROTOCOL.md) · [Ensayo](center_main.c) · [Control de frecuencia](residual_main.c) · [Auditoría](audit_center.py)

## Método

Astra propuso comparar la ventana fija A con B recentrada. Sol validó los límites, Luna implementó el receptor y Sol revisó los resultados. En B, tras dos referencias aceptadas, se proyecta el último borde con la mediana de los últimos 23 periodos por trama como máximo. Se adelanta la ventana 20 µs y se vuelve al calendario fijo si la corrección alcanza media trama. El instante real de captura determina el inicio que usará el decodificador. La nueva observación solo actualiza el reloj después de predecir. Cada brazo y cada método mantienen historiales separados. Se acepta una confirmación cuando hay un MIB válido previo compatible entre las últimas 24 observaciones válidas de la rama, con avance coherente del número de trama módulo 1024. Una confirmación tras un hueco no certifica lo ocurrido en el hueco.

Cada sesión reinicia el ESP32-S3 y comparte adquisición entre ambos brazos. Se conserva la selección inicial normalizada y el seguimiento SSS original en ambos. AB y BA alternan cada 25 tramas con 366 citas por brazo cada 50 tramas. BA también cambia la sintonía en +40 kHz. Las muestras de A y B difieren en tiempo y fase PBCH. Solo las variantes de decodificación dentro de una misma cita comparten muestras. La placa permaneció junto a la ventana según el usuario.

Cada fila abarca 366 citas, incluidos arranque, cierre y reserva. SSS cuenta referencias aceptadas. I/C/V/F cuenta intentos, CRC positivo, contenido válido y confirmaciones proyectadas. Frío y Estable cuentan intervalos de un segundo nominal con al menos una confirmación proyectada entre 180, desde la cita 0 y la 4. La cadena indica los resultados de las seis últimas citas, incluidos los cierres 360 y 364 y la reserva 365. Los huecos se cuentan en citas de medio segundo, incluidos los extremos. Retornos cuenta huecos internos seguidos de confirmación. Última k es el índice desde cero de la última confirmación proyectada.

## Ensayo original

| Orden | Ventana | Frecuencia | SSS | Conf. directa | Proyección I/C/V/F | Frío | Estable | 360–365 | Última k | Hueco | Retornos | Mayor recuperado |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AB | A | Inicial | 5 | 4 | 3/3/3/2 | 2 | 1 | 000000 | 4 | 361 | 0 | 0 |
| AB | B | Inicial | 364 | 51 | 364/51/51/50 | 27 | 26 | 000000 | 55 | 310 | 3 | 1 |
| BA | A | Inicial | 8 | 7 | 5/5/5/4 | 3 | 2 | 000000 | 6 | 359 | 0 | 0 |
| BA | B | Inicial | 365 | 360 | 364/361/361/359 | 179 | 180 | 111111 | 365 | 3 | 4 | 1 |

Dos adquisiciones directas de dos. Se capturaron las 1.464 citas, sin errores de memoria, captura o decodificador. Duraciones de pared de 184,77 y 184,11 s. El reloj de la placa midió 182,499 s entre primera y última cita de B en ambos reinicios. Entre k=4 y k=364 midió 179,9992 s, por lo que se informa también la reserva que supera los 180 s. La corrección máxima de B fue +893,37 y +841,44 µs, sin activar la guarda. A tuvo 361 y 359 predicciones fuera del intervalo 0–640. B tuvo cero en ambas. En B se rechazaron por SSS dos y una referencias respectivamente.

En AB, las últimas 310 citas proyectadas carecieron de confirmación aun manteniendo la referencia casi siempre. En BA se cubrieron todos los segundos tras el arranque, con cuatro huecos internos de una sola cita en el registro completo. B superó a A en confirmaciones en las dos sesiones, pero no cerró ambas. **FAIL del criterio de mejora repetida y de continuidad conjunta.** La sincronización temporal por sí sola no explica la pérdida.

## Control de frecuencia sobre las mismas muestras

La segunda imagen conserva las ramas 1 y 2 y añade 4 y 8. Utilizan los mismos inicios directo y proyectado respectivamente, sustituyendo el residual inicial por la frecuencia refinada en la ráfaga actual. Solo se habilitan con referencia contemporánea aceptada. El inicio proyectado sigue siendo causal, pero esta rama depende de la SSS actual. El orden rota. Las columnas de frecuencia en JSON expresan milihertz. La segunda serie fue elegida tras observar AB y se analiza por separado.

| Orden | Ventana | Frecuencia | SSS | Conf. directa | Proyección I/C/V/F | Frío | Estable | 360–365 | Última k | Hueco | Retornos | Mayor recuperado |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AB | A | Inicial | 7 | 6 | 5/5/5/4 | 3 | 2 | 000000 | 6 | 359 | 0 | 0 |
| AB | A | Medida | 7 | 6 | 5/5/5/4 | 3 | 2 | 000000 | 6 | 359 | 0 | 0 |
| AB | B | Inicial | 364 | 350 | 364/354/354/353 | 178 | 179 | 111111 | 365 | 3 | 8 | 2 |
| AB | B | Medida | 364 | 284 | 362/289/289/288 | 172 | 172 | 001011 | 365 | 3 | 56 | 3 |
| BA | A | Inicial | 7 | 6 | 5/5/5/4 | 3 | 2 | 000000 | 6 | 359 | 0 | 0 |
| BA | A | Medida | 7 | 6 | 5/5/5/4 | 3 | 2 | 000000 | 6 | 359 | 0 | 0 |
| BA | B | Inicial | 360 | 356 | 363/361/361/359 | 178 | 180 | 111111 | 365 | 4 | 3 | 1 |
| BA | B | Medida | 360 | 335 | 358/332/332/331 | 176 | 178 | 111111 | 365 | 4 | 29 | 2 |

Dos adquisiciones directas de dos y 1.464 capturas de 1.464. Sin errores de memoria, captura o decodificador. Duraciones de pared de 184,29 y 184,39 s. En B la cobertura con frecuencia inicial fue 179/180 y 180/180, con ambos cierres. Con frecuencia medida fue 172/180 y 178/180. En AB, las citas 340 y 341 tuvieron referencia aceptada, inicio proyectado 302 y medido 301. Fallaron los cuatro CRC en ambas.

En B, sobre 362 pares proyectados comunes de AB, solo el ajuste inicial confirmó 68, solo el medido 4, ambos 284 y ninguno 6. En 358 pares de BA fueron 25, 2, 329 y 2. En el inicio directo las mismas categorías dieron 71/5/279/9 y 23/2/333/2. En A las dos frecuencias empataron en los dos reinicios. **No adoptar la sustitución instantánea de frecuencia.** El control no descarta una estimación filtrada ni identifica la causa de la primera pérdida. La segunda serie no reproduce ese apagón y no permite reconstruir la frecuencia que tuvo entonces.

En conjunto la ventana B con frecuencia inicial conservó 1.453/1.464 referencias frente a 27/1.464 en A. Dio 1.121 confirmaciones proyectadas frente a 14. Cumplió cobertura caliente y cierre en dos sesiones de cuatro, con cierre en tres. Son recuentos descriptivos, no cuatro réplicas idénticas. Para distinguir atenuación, interferencia y errores del decodificador durante una nueva pérdida sostenida faltan mediciones simultáneas de calidad de las referencias PBCH y de las decisiones internas sobre la misma captura.

## Reproducción y límites

Código de partida de NoModem en la revisión 961c3ac1c07193c6ed492eb3cc1704ffa9005651, con las adaptaciones locales sib21 y sib_compare, AGPL-3.0-or-later. El recentrado amplía track_main.c y chip_clock.h. No se incorporó código nuevo de srsRAN ni de ChipCell en este ensayo. Se utilizó ESP-IDF 5.5.3 en un árbol de compilación ya preparado. rebuild.ps1 admite las variantes center y residual con un directorio de preparación nuevo para cada una. Los binarios se verificaron en la partición de aplicación antes de medir.

Desde este directorio, con Python 3.10 o posterior, para comprobar los registros sin placa

~~~text
python -B audit_center.py center_live.json center.bin
python -B audit_center.py residual_live.json residual.bin
python -B center_tables.py
~~~

Para nuevas series con la imagen correspondiente ya verificada, usar collect_center.py o collect_residual.py con los argumentos puerto, imagen y ruta de salida nueva. Requieren pyserial. Las huellas están en CENTER_SHA256SUMS. El registro permite reconstruir la temporización y contar las decisiones. No conserva muestras IQ, contenidos del MIB ni identidades. No se puede repetir el CRC desde los contadores. La revisión del código, configuración y ELF se refiere a recepción pasiva programada, sin medición instrumental de emisiones. Este ensayo no acredita conectividad bidireccional ni servicio de datos.

