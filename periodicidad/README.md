# Concentración periódica del prefijo cíclico

Ejecutar `python banco.py` desde esta carpeta con Python 3 y NumPy. La salida JSON incluye los archivos excluidos, los 39 máximos nulos por ensayo y el desglose por grupo. La ejecución guardada en [resultados.json](resultados.json) usó NumPy 2.5.3. Solo lee archivos locales, sin hardware, identificación de redes ni decodificación.

## Criterio fijado antes de abrir gps02 y gps03

Exigimos que las tres series tengan p global ≤ 0,05, que gane la misma combinación de centro solicitado, ruta y prefijo, y que cada ganador supere ambos controles de retardo. **No hubo réplica estricta** porque cambió el centro ganador en gps02. Sí hubo concentración temporal en las tres series frente al modelo de fases aleatorias.

| Serie | Válidas | Ganador con CP normal | Puntuación | Control 992 | Control 1056 | p global |
|---|---:|---|---:|---:|---:|---:|
| gps01 | 53/54 | 2626300_alt | 20,51 | 2,98 | 3,10 | 0,025 |
| gps02 | 53/54 | 2400000_alt | 18,90 | 3,98 | 3,45 | 0,025 |
| gps03 | 53/54 | 2626300_alt | 20,86 | 3,14 | 2,75 | 0,025 |

En una revisión exploratoria posterior, siete grupos de ruta alt superaron el umbral global con CP normal en las tres series (2362530, 2363730, 2400000, 2520072, 2521272, 2625100 y 2626300). El resultado depende del modelo nulo. La aleatorización también destruye transitorios y estructuras de adquisición. Una periodicidad común puede provenir de la cadena de captura. Estos datos no permiten atribuir una tecnología ni determinar la frecuencia real de origen.

## Método

1. Leer 16000 pares int8 I, −Q a 16 MS/s por archivo. Excluir cuando más del 1 % de los pares tenga alguna componente en −128 o 127. Recortar la FFT a los 15360 bins centrales y aplicar IFFT con la escala corregida. La interpolación supone continuidad periódica en los extremos.
2. Formar productos conjugados a distancia 1024 (15,36 MS/s divididos por 15 kHz). Usar solo pares que caben dentro del archivo. Probar cada desplazamiento de la máscara normal de 7680 muestras (80 y seis veces 72, cada prefijo seguido de 1024) y extendida de 1280 (256 seguido de 1024). El plegado suma únicamente los pares disponibles en los extremos.
3. Para M pares de los que n caen dentro de la máscara, restar las medias complejas interior y exterior. Multiplicar el módulo de la diferencia por √(n(M−n)/M) y dividir por la potencia media de ambas ramas. La fase temporal se maximiza por ráfaga. Tomar la mediana del grupo con mínimo dos archivos y maximizar sobre los 18 grupos y ambas máscaras. Repetir la búsqueda de fase del ganador con retardos 992 y 1056 como controles descriptivos.
4. Mantener la magnitud de cada bin e independizar sus fases uniformemente por archivo. Repetir la búsqueda completa y calcular p como (1 + máximos nulos iguales o superiores) / 40. El mínimo observable es 0,025. El detalle exploratorio usa los mismos máximos de toda la serie para cada comparación.

## Validación

Tres ráfagas sintéticas por ensayo, con inicio aleatorio, dos caminos separados por nueve muestras, ruido y desplazamiento de 3200 Hz con deriva de 400 Hz por milisegundo. Se interpolaron a 16 MS/s antes de pasar por el banco. Se recuperaron los dos tipos de prefijo en sus respectivos ensayos (27,26 y 43,07, p 0,025). Sin prefijo se obtuvo 2,55 y p 0,425. El programa verifica estos controles antes de procesar los datos reales. Un único negativo sintético no estima la tasa de falsos positivos.
