# SSS y latencia de lectura en ESP32-S3

**En una de ocho órdenes objetivo del modo rápido se leyeron 15 MIB válidos en 16 capturas.** Hubo 14 pares entre bloques distintos, con configuración coherente y avance de trama correcto. Ningún par pasó el control con una trama de desfase. La última captura no reidentificó la misma celda mediante SSS. Las cuatro repeticiones posteriores no reprodujeron los CRC. La recepción de difusión fue intermitente y la prueba no valida un enlace de datos.

## Secuencia experimental

| Etapa | Resultado |
|---|---|
| [Calidad local](../placa_sss_calidad/README.md) | La fase alterna, la frecuencia gruesa y nueve ventanas no recuperaron SF0 de forma repetida. Normalizar mejoró 39 de 50 puntuaciones objetivo con ventana válida. |
| [Selección global](../placa_sss_global/README.md) | 3 aceptaciones normalizadas frente a 0 originales. El control de la hipótesis congelada distingue el efecto de normalizar del efecto de volver a seleccionar. |
| [Reidentificación](../placa_sss_confirmacion/README.md) | 1 aceptación normalizada frente a 0 originales. Dos reidentificaciones de la misma celda en 16 capturas, 933 periodos omitidos entre ellas y 0 CRC. |
| [Latencia](ensayos.json) | 2 aceptaciones normalizadas frente a 0 originales en 8 órdenes objetivo. Una produjo CRC válidos. Ambas omitieron 60 periodos durante 16 capturas. |

En conjunto se ejecutaron 32 órdenes con 2068 ráfagas de búsqueda, incluidos los controles. Las tres series con detector completo compararon muestras pareadas dentro de cada orden. Las duraciones y reglas de parada difieren entre series, por lo que los recuentos agregados no estiman una tasa de cobertura. Ninguna consulta de eventos a Monogoto devolvió actividad. La línea quedó activa, sin registro ni sesión y con cero bytes en 24 horas.

## Ensayo de latencia

El comando fast conserva el primer candidato normalizado que supera los filtros. Aplaza la comprobación a 40 MS/s hasta restaurar la corrección de frecuencia y solo repite la identificación completa en la última oportunidad. No corrige el ancla durante la serie. Los dos predictores sin descuento temporal coinciden por construcción. Solo se considera independiente el contraste con el predictor que descuenta 2100 ciclos.

Las órdenes 1 a 4 son objetivo y las 5 y 6 son controles. Tras observar los primeros CRC se registró [una serie adicional](repeticion.json) de cuatro reinicios. La tabla incluye las únicas órdenes con ancla.

| Orden | Edad inicial y final | CRC con descuento | CRC sin descuento | Pares coherentes entre bloques | Reidentificación final |
|---|---|---:|---:|---:|---:|
| 2 | 720 a 1470 ms | 15/16 | 0/16 | 14 | 0/1 |
| 10 | 1700 a 2450 ms | 0/16 | 0/16 | 0 | 0/1 |

La separación de la primera y última captura bajó de 9480 ms en norm a 750 ms en fast. Se calcula como 15 intervalos más los periodos omitidos, a 10 ms por periodo. La reducción es observable. Las series no aíslan la edad inicial de las variaciones de recepción. Los 15 mensajes no representan tramas consecutivas. La configuración confirmada fue de 50 bloques de recursos y 4 puertos. No hay evidencia de que quitar el descuento mejore el resultado. La identificación final y el avance de los mensajes son comprobaciones distintas. Ninguna serie satisfizo ambas simultáneamente.

## Método

Prueba de recepción pública en el ESP32-S3. El detector de referencia selecciona una fase de muestreo por pico, puntúa los formatos y mitades, conserva el mejor candidato por raíz y aplica los filtros antes de exigir SF0. El segundo detector divide el producto complejo de cada tono por la raíz cuadrada de la potencia estimada del canal en ese tono más el 1 % de la media de los 62 tonos. El objetivo es limitar el peso de los tonos dominantes sin amplificar en exceso los mínimos. Se recalcula la energía de referencia. No cambian los umbrales.

Cada línea G incluye cuatro comprobaciones internas de réplica y, por cada brazo, métrica máxima, margen sobre 1,8 veces el segundo valor del mismo candidato, aceptación SF0 y cambio de candidato frente al original. El máximo sin filtros puede diferir del ganador aceptado. Los brazos son original, normalizado, original permutado y normalizado permutado. La permutación usa (17 k) módulo 62. El campo frozen puntúa con normalización la hipótesis original sin volver a elegir. Se descartan los máximos nulos para comparar puntuaciones y se conservan todos los registros al contar aceptaciones.

[Plan](plan.json) · [Serie y consultas](ensayos.json) · [Resumen](resumen.txt) · [Binario](bin/cell_scan.bin) · [Integridad](SHA256SUMS)

Ejecutar python analiza.py desde la carpeta y tests/probar.cmd desde un directorio de compilación con MSVC. Para ESP32-S3 aplicar overlay sobre NoModem c47d28d62d4e1b0a96826e987c8fd857d81acecb y compilar apps/cell_scan con ESP-IDF 5.5.3. Cada comando UART0 a 115200 termina en LF tras READY y parte de un reinicio. Las consultas getThingEvents son acumuladas desde el inicio. Sin transmisión ni carga de claves comerciales.
