# PBCH con frecuencia conocida en el ESP32-S3

[Protocolo previo](KNOWN_PROTOCOL.md) · [Medición](known_live.json) · [Huellas](KNOWN_SHA256SUMS) · [Prueba de recepción anterior](PBCH_RESULTS.md)

## Resultado

**PASS del control digital.** Con una señal sintética limpia, el desfase sin corregir basta para reproducir la pérdida. El decodificador de la placa recupera el contenido correcto si recibe la frecuencia exacta. La causa de la pérdida en recepción física sigue abierta, porque en aquel ensayo se entregó una estimación y las muestras atravesaron la radio real.

Con inicio nominal y frecuencia inyectada de ±3.000 o ±4.000 Hz, se obtuvieron los siguientes mensajes válidos con todos los campos correctos.

| Corrección digital | Un puerto | Dos puertos | Cuatro puertos | Total |
|---|---:|---:|---:|---:|
| Exacta | 4/4 | 4/4 | 4/4 | 12/12 |
| Ninguna | 0/4 | 0/4 | 0/4 | 0/12 |
| Mitad | 0/4 | 0/4 | 2/4 | 2/12 |
| Invertida | 0/4 | 0/4 | 0/4 | 0/12 |

La media corrección recuperó únicamente los dos casos de cuatro puertos con ±3.000 Hz. Las mismas cuentas se repitieron con errores de inicio de +1, −1, +8 y −8 muestras en la rejilla de 15,36 MS/s. La corrección exacta recuperó 60/60 llamadas válidas con desfase no nulo. Los errores de inicio positivos alcanzan una cola artificial de ceros. No extrapolar esa tolerancia al canal físico.

Incluyendo los controles de 0 Hz, el criterio primario dio 15/15 válidos exactos y 15/15 rechazos de CRC alterado. En las 600 llamadas se recuperaron 130/300 válidos y se rechazaron los otros 170. Los 300 negativos fueron rechazados. Cero aceptaciones incorrectas y cero errores internos. La ruta FSTD se intentó 520 veces. Sus cinco descartes por puertos corresponden al mismo vector de dos puertos, +3.000 Hz con media corrección y los cinco inicios. No hubo descartes degenerados.

## Alcance y reproducción

Se registró una ejecución completa desde el reinicio del colector hasta DONE en 11,618 s, incluida la salida UART. Son 30 bloques por 20 combinaciones, con modos coincidentes a 0 Hz. No son 600 observaciones independientes. Los segmentos son 0, 3 y 1 para uno, dos y cuatro puertos respectivamente. El canal y el segmento cambian con los puertos, así que no se puede concluir que cuatro puertos ofrezcan más tolerancia.

Astra localizó iq_known, Sol revisó el protocolo y Luna generó las entradas y el trabajador de la placa. Los 20 vectores de uno y dos puertos coinciden con freeze.py antes de añadir 25 muestras. Los 10 de cuatro puertos son una extensión interna. Una comprobación por FFT e inversión matricial recuperó 4.800/4.800 signos usando el mismo codificador de referencia. No certifica conformidad normativa. El valor máximo fue 286 frente al límite 511. La suma SHA-256 de las palabras de entrada con relleno en orden little endian fue 4004f1b4e879cded37d01457c1dc1110f5de0c397db156d61a7827546214bbfa.

El firmware known_main.c llama directamente al decodificador instrumentado del ensayo previo sin iniciar la radio. No prueba adquisición, sincronización PSS/SSS, ruido, desvanecimiento, temperatura, tráfico ni enlace de operador. La prueba usa esp_sdr_mib_decode del árbol de NoModem fijado por rebuild.ps1, con el mismo instrument_driftpb.py y driftpb_diag.h. No añade código de otras pilas. La placa solo recibe vectores sintéticos de la memoria de programa.

Para reproducir en la PC desde este directorio con Python y NumPy

~~~text
python -B verify_known.py
python -B audit_known.py known_live.json
~~~

Para reconstruir, usar rebuild.ps1 con variante known, ESP-IDF 5.5.3, Python con NumPy y un directorio de preparación nuevo. El registro de una placa ya preparada usa collect_known.py con puerto, imagen y archivo nuevo. La imagen inicia las pruebas automáticamente. La zona de aplicación utilizada se respaldó y verificó antes de escribir. La cola GPS y el arranque están fuera de esa zona.

## Control conjunto de sincronización y decodificación

Se añadieron PSS y SSS de la primera subtrama con el mismo desfase de frecuencia a cada uno de los 30 vectores. Las muestras desde la palabra 8.025 permanecen idénticas. Los seis bloques por frecuencia comparten el prefijo, por lo que hay cinco condiciones de sincronización. Se emplea PCI conocido, semilla de frecuencia cero, la función find_reference extraída de driftpb_main.c y el mismo decodificador. La referencia se mide una vez y alimenta las cuatro ramas. No se emplea la frecuencia inyectada en las ramas de frecuencia medida.

| Inicio | Frecuencia | Válidos correctos | CRC alterados rechazados |
|---|---|---:|---:|
| Conocido | Conocida | 15/15 | 15/15 |
| Conocido | Estimada | 15/15 | 15/15 |
| Estimado | Conocida | 15/15 | 15/15 |
| Estimado | Estimada | 15/15 | 15/15 |

La ejecución registró 120 filas en 6,354 s. Se aceptó la referencia en 30/30 bloques. Todos los inicios medidos quedaron en 25 frente al 24 previsto. El error absoluto de frecuencia tuvo mediana 12,347 Hz y máximo 26,004 Hz. La huella de los vectores conjuntos es 4e53e958c13b1aaace9470d51620ab6ddbffe6109b881445a48af5b6ea596095. Para reconstruir se usa la variante jointknown. La comprobación en PC se ejecuta con `python -B audit_jointknown.py jointknown_live.json`.

**Conclusión.** En la entrada limpia no se reprodujo un fallo sistemático del estimador ni de la compensación al introducir un desplazamiento constante de hasta ±4 kHz en los puntos ensayados. Sin compensar el desplazamiento se perdió el mensaje. El ensayo no mide una deriva a lo largo de minutos, error de tasa de muestreo, ecos, interferencias, ruido o distorsión del frente de radio. Tampoco comprueba adquisición sin conocer la identidad. El siguiente contraste discriminante sería separar el error de tasa de muestreo de la desviación de portadora y degradar de forma controlada la referencia y el PBCH por separado. No se modificaron los algoritmos ni los criterios de aceptación del receptor.

