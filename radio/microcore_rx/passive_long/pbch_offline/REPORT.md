# PBCH en PC con entradas sintéticas conocidas

**Resultado global FAIL por un falso positivo.** Se mantuvieron los 1936 casos originales y todos los criterios. No se cambió el algoritmo. La aceptación de un bloque aislado no demuestra una confirmación coherente entre varios bloques.

## Método

Astra propuso el corte a la entrada de las 480 componentes reales posteriores a la ecualización. Sol revisó las condiciones de validación y Luna implementó el banco. Se fijaron los vectores y sus salidas esperadas en [protocol.json](protocol.json) y [vectors.jsonl](vectors.jsonl) antes de ejecutar el decodificador. SHA-256 de los vectores `7ef6b4d14c1209d24017dc895c61e8974170b7eb73e1789530dc5e04b9a88c39`.

La referencia es un codificador independiente en [Python](vectors.py) con MIB conocido, CRC mediante binascii.crc_hqx, máscaras por puertos, convolución circular por índices, permutación por inversión de bits y secuencia Gold escalar. Se comprobaron retorno, indicador ok, ancho, los dos campos PHICH, SFN, puertos y aceptación usable. Se conserva la primera respuesta del receptor incluso si aparece antes del segmento codificado. Los casos positivos cubren 6 anchos × 4 segmentos × 3 configuraciones de puertos × 8 opciones PHICH, con PCI variados y SFN incluidos 0 y 1023.

[run.py](run.py) compila fragmentos literales de la fuente local preparada en D:/SkynetScratch/mcrx01. De dl_rar.c se usan la permutación, el Viterbi, el CRC y la parte final de MIB_DECODE. Se incluyen los tipos, la secuencia de sequence.c y usable de confirmation.h. El arnés sustituye la entrada y la gestión de memoria por componentes sintéticas y buffers locales. La referencia Python es independiente del código C. No es una segunda implementación completa de un receptor.

## Resultados por clase

| Clase | Casos | Retorno positivo | Utilizables | Desacuerdos |
|---|---:|---:|---:|---:|
| Mensaje válido | 576 | 576 | 576 | 0 |
| PCI incorrecto | 576 | 1 | 1 | 1 |
| CRC alterado antes de codificar | 576 | 0 | 0 | 0 |
| Ancho reservado con CRC correcto | 192 | 192 | 0 | 0 |
| Contenido cero con CRC correcto | 12 | 0 | 0 | 0 |
| Silencio | 4 | 0 | 0 | 0 |

La política vigente descarta el contenido cero. En los anchos reservados el decodificador devuelve nprb = −1 y usable lo rechaza. No se mezclan estas dos reglas con los rechazos por CRC.

**Caso 1093.** El control 1092 con PCI sintético 364 devuelve 50 PRB, PHICH 1/0, SFN 439, segmento 3 y un puerto. Al aplicar exactamente la misma entrada con PCI 365, el receptor devuelve como utilizable un mensaje distinto de 15 PRB, PHICH 0/0, SFN 962, segmento 2 y dos puertos. El control 1094 con un bit de CRC alterado se rechaza. El desacuerdo no permite inferir una tasa de falsos positivos en radio ni atribuir las pérdidas físicas a esta causa.

## Reproducción y procedencia

En una copia de esta carpeta, desde una consola de desarrollo de MSVC x64 con Python, ejecutar `python -B run.py --root D:/SkynetScratch/mcrx01`. Mantener los vectores originales. El programa reconstruye el arnés en una carpeta temporal y escribe [results.jsonl](results.jsonl) y [summary.json](summary.json). Se espera código de salida 1 por el desacuerdo. Verificar que se crearon los resultados y que el SHA-256 de results.jsonl coincide con `bb134505c088570c5da8a6a28d2ea303dfe75590cd9e0331dc90b22b10e5affe`. MSVC 19.44 con /std:c11 /Od /W4 emitió dos advertencias C4244 de conversión a uint8_t. No se suprimieron.

El resumen registra las huellas y líneas de cada fragmento. Base NoModem c47d28d62d4e1b0a96826e987c8fd857d81acecb, con modificaciones locales. Fragmentos de receptor y sequence.c bajo AGPL-3.0-or-later. El identificador srsRAN 4G cc8f48a78464c4f1ac70201073279296caa827fd corresponde a las cabeceras inventariadas en [procedencia](../../passive_validation/PROVENANCE.md). No se presenta como revisión exacta del puerto C modificado. No se ejecutó el decodificador PBCH completo de srsRAN. El control SSS del ciclo anterior es distinto y no se incluye en los totales.

## Límite y medición propuesta para revisión

Las entradas ideales no atraviesan adquisición, FFT, estimación de canal, ecualización ni la comprobación entre bloques. No se ejecutó código en el ESP32-S3. Los registros físicos anteriores no contienen las mismas 480 componentes por bloque. La primera divergencia física sigue sin localizarse.

1. Antes de medir, fijar duración, intentos, versión, umbrales y límites de almacenamiento. Conservar todos los intentos y marcar pérdidas del registro. Mantener una ejecución de control para detectar si la instrumentación altera los tiempos.
2. En recepción exclusivamente pasiva, conservar localmente solo los elementos de difusión PBCH necesarios y los 480 valores previos a la decodificación en cada bloque. Registrar identificador de ensayo, tiempo relativo, desplazamiento, estado del prefijo, estimaciones de canal, rechazos, resultado por segmento, CRC y coherencia. Excluir tráfico privado, coordenadas, tiempos absolutos y credenciales.
3. Reproducir las mismas entradas en el código de la placa y un decodificador independiente. Comparar por etapa, incluyendo los bloques fallidos y sus vecinos. Si ambas salidas coinciden desde los valores ecualizados, usar los elementos PBCH anteriores a la ecualización para acotar la discrepancia. Declarar no observable cualquier etapa que carezca de datos equivalentes.

Plan pendiente de revisión. No hubo capturas nuevas, conexión a redes, emisiones ni cambios en MicroCore o la salva GPS.

## Validación D

Sol regeneró los 1936 vectores en una carpeta temporal, comprobó los siete fragmentos, contrastó el codificador con una implementación independiente y obtuvo el mismo archivo de resultados byte por byte. Luna también reprodujo el caso 1093 en un proceso aislado. [verify.py](verify.py) permite repetir la verificación sin reemplazar los informes. PASS de reproducibilidad y FAIL de aceptación completa.
