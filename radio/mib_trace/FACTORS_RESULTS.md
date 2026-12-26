# Seguimiento de reloj, interferencia, ruido y distorsión en ESP32-S3

[Protocolo](FACTORS_PROTOCOL.md) · [Huellas](FACTORS_SHA256SUMS) · [Banco de partida](KNOWN_RESULTS.md)

## Qué se comparó

Astra propuso las pruebas, Sol validó el diseño, Luna implementó los controles y Sol revisó los datos. El banco digital y las mediciones físicas se separan. Ninguna prueba requiere credenciales, conexión al operador ni transmisión intencional. En recepción real se conservaron estadísticas, sin grabar muestras ni identificadores. Los binarios de diagnóstico se cargaron temporalmente en la partición de aplicación.

## Perturbaciones aisladas en el chip sin inicialización de radio

30 entradas por condición, 15 válidas y 15 con CRC alterado, cinco desfases y tres configuraciones de puertos y segmento. En cada entrada se probó el tiempo y la frecuencia conocidos, la frecuencia estimada, el tiempo estimado y ambas estimaciones. El control asistido se ejecuta incluso cuando falta referencia. Las cuatro decisiones comparten muestras. Los resultados siguientes son los de la rama que estima ambas cantidades, contando las entradas sin sincronización en el denominador.

| Factor aislado | Referencias aceptadas | Válidos recuperados |
|---|---:|---:|
| Limpio | 30/30 | 15/15 |
| Reloj ±5, ±20 y ±200 ppm | 180/180 | 90/90 |
| Ruido complejo a 20 y 0 dB, por zona | 120/120 | 60/60 |
| Tono de +165 kHz en sincronización a 0,3 veces RMS | 24/30 | 12/15 |
| Mismo tono en sincronización a 1 vez RMS | 0/30 | 0/15 |
| Mismo tono sobre PBCH en ambos niveles | 60/60 | 30/30 |
| Componente continua a 0,1 y 1 vez RMS, por zona | 120/120 | 60/60 |
| Recorte a 80 y 40 % del pico, por zona | 120/120 | 60/60 |
| Desequilibrio de ganancia I/Q de 1 y 3 dB, por zona | 120/120 | 60/60 |

Se completaron 810 entradas y 3.132 de las 3.240 llamadas previstas. Los 36 rechazos SSS omitieron 108 llamadas dependientes de la referencia. Los 1.566 intentos positivos ejecutados devolvieron los campos correctos y no se aceptó ninguno de los 1.566 negativos. Hubo 53.116 componentes limitadas intencionalmente, cero saturaciones adicionales y cero cambios de muestras fuera de la zona seleccionada. La prueba del tono explica un mecanismo de pérdida de sincronización. No reproduce el fallo prolongado con SSS aceptada.

Las pruebas por zona cambian solo la referencia o solo las muestras de datos. Esto no hace independientes sus mediciones. La decimación usa la media de todo el bloque, por lo que incluso un cambio limitado al PBCH puede afectar la estimación. En las 300 entradas con modificación solo de datos cambió la frecuencia estimada hasta 340,046 Hz.

El error de reloj se aplica por remuestreo lineal de un bloque de 13.025 muestras, con origen conservado y ceros fuera del bloque. No hay acumulación entre bloques. El ruido usa una semilla determinista por pareja y el tono una frecuencia y fase concretas. La ganancia diferencial no modela error de fase. El recorte digital no equivale a toda la compresión analógica. No se obtuvieron probabilidades de error del equipo real.

## Dos sesiones físicas de referencia

En cada reinicio se intercalaron 366 citas de ventana fija A y 366 de ventana recentrada B. Cada brazo recibe tramas diferentes. Las comparaciones principales se hacen en B con el inicio proyectado y la misma ganancia. La primera y la segunda sesión obtuvieron respectivamente 37 y 357 MIB válidos entre 364 intentos con la frecuencia fija. La cobertura tras el arranque fue de 19 y 180 intervalos de un segundo sobre 180. Se capturaron las 1.464 citas.

Las estadísticas se calcularon sobre 4.575 muestras de banda completa en el intervalo del PBCH, solo con SSS e inicio proyectado válidos. De 729 ventanas medibles, 721 fueron de B. No hubo valores en los extremos digitales entre 6.670.350 componentes I/Q. La medición agregó como máximo 3,590 ms. No descarta compresión antes del conversor. Las estadísticas incluyen otras señales dentro de la banda y no miden de forma aislada el ruido o interferencia del PBCH.

| Medianas en B | Válidos 1 | Fallos 1 | Válidos 2 | Fallos 2 |
|---|---:|---:|---:|---:|
| Ventanas | 37 | 323 | 354 | 7 |
| Energía de la media sobre energía total | 97,19 % | 97,16 % | 97,25 % | 97,13 % |
| Cociente de varianzas I/Q | 0,974 | 0,982 | 0,955 | 0,969 |
| Energía relativa a +165 kHz en ppm | 23 | 17 | 26 | 46 |

Los siete fallos de la segunda sesión son pocos para atribuir un efecto al tono. La mediana de energía de la media fue parecida con o sin lectura. El efecto relevante puede estar en cómo interactúan la media y la corrección de frecuencia.

## Prueba física emparejada

Se conservó el instante proyectado. Cada pareja usa exactamente la misma ráfaga y frecuencia. La rama 2 aplica la frecuencia instantánea de PSS y la 8 además resta la media compleja de las 4.575 muestras antes de rotar la fase en los símbolos 7 a 10, incluidos los pilotos y el segundo intento FSTD. Las ramas 1 y 4 hacen el mismo contraste con frecuencia residual fija. El orden rota. Se cuentan por separado los MIB válidos y los compatibles con el historial de su rama. La compatibilidad depende de lecturas anteriores.

De las 366 citas de B por sesión, se exigen referencia aceptada, tiempo proyectado utilizable y ambas decisiones. Las cifras de cobertura cuentan segundos con lecturas tras el arranque. Las citas de A se conservan en los datos como control de ventana fija.

| Sesión B | Comparables | Válidos 2 → 8 | Ganados / perdidos | Confirmados 2 → 8 | Válidos 1 → 4 en esos pares | Cobertura 2 → 8 |
|---|---:|---:|---:|---:|---:|---:|
| Primera | 364 | 155 → 364 | 209 / 0 | 154 → 363 | 114 → 114 | 109 → 180 |
| Segunda | 360 | 359 → 358 | 1 / 2 | 357 → 357 | 358 → 359 | 180 → 180 |
| Réplica | 363 | 47 → 360 | 313 / 0 | 46 → 359 | 50 → 50 | 28 → 180 |

Cobertura significa al menos una confirmación por par de citas entre k=4 y k=363. Se excluyeron del contraste 2, 6 y 3 citas, respectivamente. El campo de frecuencia está en milihertz. En la primera sesión hubo 17 pares con frecuencia instantánea absoluta ≥2.450 Hz (1 → 17 válidos) y en la segunda ninguno. En la segunda se perdieron k=293 y 351 y se recuperó otra lectura. No se eligió una variante por sesión.

Se fijó antes de la réplica un mínimo de 60 pares de frecuencia alta y mejora neta en válidos y confirmados. La petición RTS duró 120 s con cero bytes recibidos, sin termometría ni prueba independiente de estado eléctrico. Hubo 268 pares altos, 0 → 265 tanto válidos como confirmados. Con la mediana de cinco, 0 → 258 de 261. Los últimos 60 intentos dieron 0 → 58 válidos. PASS descriptivo en esta placa. Las observaciones consecutivas no son ensayos independientes. Se mantienen tres fallos aun después del centrado.

## Deriva observada

En seis ventanas de 30 s por sesión se comparó el cambio respecto a la primera ventana de la pendiente robusta de tiempos de referencia y de la mediana de frecuencia PSS. El cambio predicho se calcula multiplicando la variación en ppm por la frecuencia en MHz con el signo inverso. Los pares finales predicho / medido en Hz fueron +2298 / +2239, −142 / −215, +1622 / +1572, −27 / +44 y +3134 / +3061. La máxima discrepancia entre ventanas fue 138 Hz. Ambas estimaciones usan referencias compartidas. Son compatibles con deriva común, sin aislar el reloj del conversor, el de CPU ni el del oscilador de radio. Tampoco demuestran calentamiento.

## Control sintético de la interacción

Con tiempo y frecuencia exactos, se normalizó la parte variable a RMS 6 y se añadieron por separado 0, +38, −38, +38j y −38j. Se usaron 0, +3000, −3000, +4000 y −4000 Hz. En cada combinación ambas ramas acertaron 3/3 positivos y rechazaron 3/3 negativos. Total por rama 75/75 y cero aceptaciones falsas de 75. Sin saturación. Las medianas con desplazamiento estuvieron entre 97,5536 y 97,5571 %. Se verificaron las muestras por huella y los niveles en Python.

El control ideal no reproduce la pérdida. Como contraste exploratorio, agrupando la réplica por valor absoluto de la frecuencia instantánea en intervalos de 1 kHz desde cero, la rama original obtuvo 30/31, 17/38, 0/65, 0/168 y 0/61. La centrada obtuvo 31/31, 38/38, 64/65, 167/168 y 60/61. La mediana de la fracción continua permaneció entre 97,55 y 97,70 %. El tiempo transcurrido y la frecuencia varían juntos. No se deduce un umbral operativo.

## Dictamen D y límites

Sol verificó el resultado físico descriptivo y el resultado negativo del banco ideal. Verificó las huellas de los binarios y registros. La reutilización del directorio de compilación impide certificar retrospectivamente cada fuente temporal exacta. La intervención funciona en los dos recorridos con deriva, sin ventaja consistente en el recorrido estable. No se demuestra el origen físico de la media, el peso relativo de ruido e interferencias reales, ni un enlace bidireccional. El siguiente control discriminante sería mantener fija la potencia variable total y variar la fracción que corresponde a la señal útil frente a ruido y otras portadoras, cruzándola con el error de estimación de frecuencia. Esa fracción no se mide con las estadísticas actuales.

Se restauró y verificó la zona de aplicación de 0x1C0000 bytes desde 0x10000, MicroCore y los nueve módulos. La copia de GPS conserva su SHA-256. Sin cambio permanente al receptor.

## Reproducción local

Desde esta carpeta, con Python y NumPy, sin conectar la placa, ejecutar

```text
python -B audit_factors.py factors_live.json
python -B verify_factors.py factors_live.json
python -B audit_frontstats.py frontstats_live.json
python -B audit_dcpairs.py dcprobe_live.json dcrepeat_live.json
python -B clock_relation.py frontstats_live.json dcprobe_live.json dcrepeat_live.json
python -B audit_dcbench.py dcbench_live.json
```

Para recompilar, usar rebuild.ps1 con un Stage nuevo por variante (factors, frontstats, dcprobe, dcbench) y el Repo de NoModem en 961c3ac1c07193c6ed492eb3cc1704ffa9005651. La réplica reutiliza dcprobe. El manifiesto contiene las huellas de los artefactos locales principales.

