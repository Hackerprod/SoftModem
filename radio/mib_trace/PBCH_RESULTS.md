# Diagnóstico de pérdidas del PBCH en ESP32-S3

[Protocolo y enmiendas previas a cada serie](PBCH_PROTOCOL.md) · [Huellas](PBCH_SHA256SUMS)

## Qué se midió

Ciclos ABCD con Astra en el diseño, Sol en la revisión del plan y la verificación independiente, Luna en la instrumentación. Se conservaron la selección inicial normalizada, el seguimiento SSS original, los umbrales, la comprobación del MIB y la proyección temporal del ensayo de [recentrado](CENTER_RESULTS.md). Cada reinicio intercala un brazo A de ventana fija y un brazo B recentrado. Hay 366 oportunidades por brazo cada 50 tramas. Los brazos reciben ráfagas diferentes. Las variantes dentro de cada cita usan exactamente las mismas muestras. Solo se conservan estadísticas. Ninguna prueba utiliza la SoftSIM, transmite intencionalmente, se registra ni mide acceso a datos.

La marca SSS indica aceptación de la referencia de sincronización. No garantiza un canal de difusión decodificable. El CRC registrado es el resultado aceptado que devuelve el decodificador; los rechazos internos por puertos o mensajes degenerados se cuentan aparte. Validez exige además que los campos sean utilizables. Confirmación exige compatibilidad temporal y de configuración con una observación previa de esa misma rama. La cobertura cuenta segundos nominales con al menos una confirmación, agrupando de dos en dos las citas 4–363. El cierre es la cita 364 y 365 es reserva. Los 180 intervalos nominales pueden diferir de 180 segundos físicos por milisegundos. No hay observación continua entre citas.

## Primera serie. Referencias, repetición y prefijo cíclico

Dos adquisiciones directas. AB a la sintonía inicial, BA con +40 kHz e inversión de orden. Las sondas adicionales a 40 MS/s no superaron el corte en ninguno de los cuatro intentos. Se mantienen los dos reinicios y se informa esta discrepancia. El criterio previo para continuar era la adquisición del receptor principal.

| Medida del brazo B | AB | BA |
|---|---:|---:|
| SSS aceptada sobre 366 | 364 | 359 |
| Intentos proyectados | 364 | 364 |
| Válidos y confirmados | 55 y 54 | 344 y 343 |
| Segundos desde frío y tras arranque, sobre 180 | 31 y 30 | 179 y 180 |
| Cierre | No | Sí |
| Pares con SSS, inicio directo y proyectado | 362 | 357 |
| Válido en ambos / solo directo / solo proyectado / ninguno | 55 / 0 / 0 / 307 | 336 / 1 / 1 / 19 |

En A solo hubo 5 y 7 referencias y 2 y 4 confirmaciones proyectadas. En B, AB falló por primera vez en ambos inicios en k45 y volvió en k46. Tras k66 faltaron 299 resultados proyectados seguidos, 297 con SSS e inicio directo también fallido. En BA el primer fallo simultáneo fue k94. El rechazo de puerto en k281 de AB ocurrió en la prueba exploratoria de prefijo cíclico, sin efecto en los controles. Sin fallos internos del decodificador ni rechazos posteriores por campos inutilizables.

Se midió la coherencia entre pilotos adyacentes de las referencias centrales sin cruzar la subportadora central. R mide la energía tras combinar las cuatro repeticiones, dividida por cuatro veces la energía anterior. Se calcula el máximo de las cuatro fases con una secuencia independiente, antes de Viterbi, sin cambiar sus entradas. R está sesgada al alza por el máximo. La segunda ruta de diversidad (FSTD) solo se ejecuta cuando la inicial no da resultado. No se infiere el número físico de antenas por haberla intentado.

En los pares con SSS, la mediana de R en la segunda ruta proyectada cayó de 0,439 a 0,277 (AB) y de 0,487 a 0,364 (BA) entre aciertos y fallos. Comparando cada fallo con el promedio de sus aciertos anterior y posterior de la misma fase relativa, las diferencias medianas fueron −0,073 (7 casos) y −0,118 (20 casos). El apagón final no tiene vecino posterior. En k67 R incluso subió de 0,333 a 0,343. No se justifica un umbral nuevo. La energía mediana de los pilotos 0/1 en los fallos fue mayor, lo que no permite atribuirlo a falta de potencia. Es energía sin calibrar y puede incluir interferencias.

Ningún par superó el umbral de calidad CP de 0,36. El contraste primario de frecuencia por prefijo cíclico no es evaluable. En todos los intentos proyectados de B con CP finito, aplicarlo experimentalmente dio 0/364 y 25/364 válidos, sin recuperar ningún fallo del control. CP mide la banda completa. No se habilitó como corrección de uso normal.

## Segundo control. Frecuencia en un inicio común

Se repitió AB dos veces sin variar la sintonía y con adquisición directa. Antes de la primera hubo una solicitud RTS de 120,001 s. El puerto indicó 4.081 bytes pendientes. No se puede acreditar silencio, reset continuo ni una temperatura concreta. El siguiente reinicio fue inmediato. Ambos pasaron CHECK. El orden temporal y las condiciones del canal siguen confundidos.

En B sobre los mismos inicios proyectados se alternaron cuatro frecuencias. F conserva el ajuste inicial, P usa la estimación instantánea de la sincronización primaria, M la mediana de las últimas cinco estimaciones aceptadas y D suma a F la variación de M respecto de la primera mediana. No se alimenta el reloj con estas decisiones.

| Indicador | Después de la pausa | Reinicio inmediato |
|---|---:|---:|
| SSS sobre 366 | 363 | 365 |
| Intentos F / válidos / confirmados | 364 / 40 / 39 | 364 / 363 / 362 |
| Cuartetos comunes | 359 | 361 |
| Válidos comunes F / P / M / D | 37 / 34 / 38 / 34 | 360 / 350 / 357 / 357 |
| Primeras 60 citas, comunes | 54 | 55 |
| Válidos F / P / M / D al inicio | 37 / 30 / 34 / 30 | 55 / 55 / 55 / 55 |
| Últimas 60 citas, comunes | 60 | 60 |
| Válidos F / P / M / D al final | 0 / 0 / 0 / 0 | 60 / 56 / 60 / 60 |
| Segundos con confirmación tras arranque F / P / M / D | 22 / 25 / 25 / 23 | 180 / 180 / 180 / 180 |
| Cierre k364 | Ninguna | Todas |
| Mediana PSS, primeras y últimas 60 citas con referencia | +1.120 a +4.228 Hz | +40 a +77 Hz |

La ventana fija A solo dio 5 y 8 referencias. En B el error temporal absoluto mediano fue una muestra al principio y al final en ambas sesiones. F tuvo su última confirmación en k52 en la primera. De los 280 cuartetos con mediana de frecuencia de al menos +2.450 Hz, P, M y D recuperaron una única confirmación común en k277 tras 205 oportunidades seguidas sin confirmación. La comprobación usa historial anterior. No son tres pruebas independientes ni se conserva el contenido para compararlo. El umbral descriptivo se eligió al observar la primera serie de deriva, no como criterio de recepción. En el reinicio inmediato solo k114 falló simultáneamente en las cuatro ramas comunes.

La segunda ruta de diversidad se desglosó por parejas 0/2 y 1/3 usando el mismo segmento que maximiza la repetición total. En los cuartetos de la primera sesión, con F válido las medianas fueron 0,376 y 0,522. Con F fallido fueron 0,276 y 0,279. La coherencia de los pilotos 2 y 3 pasó de 0,354 y 0,588 a 0,168 y 0,397 respectivamente. Ambas parejas pierden coherencia. No se aisló un único puerto defectuoso. No hay evidencia para reemplazar el ajuste fijo de forma permanente con estas alternativas.

## Control final. Punto medio H entre F y M

Una sesión AB tras 120 s de RTS solicitado con 358 bytes pendientes, sin garantía de silencio. La rama A tuvo cinco referencias. B conservó 362/366 y hubo 358 cuartetos comunes. En F, P, M y H la cobertura tras arranque fue 22, 31, 35 y 29 segundos de 180, sin cierre. Las últimas 60 citas incluyeron 58 cuartetos y ninguno produjo un MIB válido.

| Estrato en B | Cuartetos | F | P | M | H |
|---|---:|---:|---:|---:|---:|
| M ≥ +2.450 Hz | 264 | 0 | 2 | 2 | 0 |
| Resto | 94 | 40 | 46 | 51 | 49 |

En el tramo alto P y M confirmaron en las mismas citas k105 y k112; el historial puede incluir observaciones anteriores al tramo. En esas 264 comparaciones la mediana de R en FSTD pasó de 0,278 con F a 0,290 con H, sin rescatar lecturas. En el resto H ganó 11 y perdió 2 respecto de F. Los resultados no respaldan incorporar la semicorrección.

## Dictamen

Sol D validó la integridad de las tres imágenes y las cinco sesiones. Se capturaron las 3.660 citas sin errores internos. La continuidad repetida y las correcciones propuestas no superaron la prueba. En B la referencia se mantuvo en 1.813/1.830 ocasiones. La cobertura tras arranque con el ajuste inicial fue 30, 180, 22, 180 y 22 segundos de 180. Las tres pérdidas prolongadas coincidieron con aumento de la frecuencia estimada y degradación de la repetición antes de la decodificación de canal. Es una asociación, no una explicación física demostrada. Ninguna corrección aplicada a las mismas muestras recuperó la continuidad. Las cinco sesiones fueron nuevas, con reinicios, sin descartar intentos.

## Auditoría y límites

Para reconstruir cada variante en una carpeta nueva, usar rebuild.ps1 con el repositorio indicado en el [README](README.md), ESP-IDF 5.5.3 y la variante pbch, driftpb o halfpb. Se usó el árbol temporal existente con el receptor de NoModem 961c3ac1c07193c6ed492eb3cc1704ffa9005651 y las adaptaciones locales sib21 y sib_compare. La instrumentación modifica una copia temporal de dl_rar.c y utiliza el generador de secuencias ya integrado. El parche de frecuencia intermedia se genera con make_halfpb.py. No se incorporaron nuevas fuentes de srsRAN. Código de receptor AGPL-3.0-or-later.

Comprobación de las trazas sin placa con Python 3.10 o posterior desde esta carpeta

~~~text
python -B audit_pbch.py pbch_live.json
python -B audit_driftpb.py driftpb_live.json
python -B audit_driftpb.py halfpb_live.json
~~~

Los scripts de recogida son collect_pbch.py, collect_driftpb.py y collect_halfpb.py. Usan pyserial y requieren el puerto, la imagen correspondiente ya verificada y un archivo nuevo. En los listados de pares el orden es ninguno, solo primera, solo segunda y ambas. Las métricas de frecuencia con sufijo mhz están en milihertz. La energía en centidB no está calibrada a potencia recibida. Las trazas no permiten recomputar el CRC ni comparar el contenido de dos mensajes. La revisión de recepción pasiva se basa en el código y la imagen, sin instrumentación externa de emisiones.

Para aislar el origen físico queda por comparar con una señal conocida bajo condiciones controladas, o medir en paralelo una referencia independiente de frecuencia y calidad de canal. Las pruebas de la placa por sí solas no permiten separar deriva del oscilador, propagación, interferencias y distorsión del receptor. No se recomienda seguir variando coeficientes a partir de estos mismos datos.

