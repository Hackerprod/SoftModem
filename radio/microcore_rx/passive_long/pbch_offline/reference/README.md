# Referencia circular exacta sobre símbolos PBCH ideales

El decodificador de referencia coincidió en todos los campos de las 1936 primeras salidas del banco original. **Ambos aceptaron el caso 1093 con PCI incorrecto.** El segmento aceptado corresponde a un óptimo único. El desempate y la aproximación al cierre circular no explican esa aceptación en este caso. La prueba empieza después de la demodulación y no evalúa la confirmación entre tramas.

## Caso 1093

| Segmento | Máximo | Rutas óptimas | Palabra elegida (hex) | Puntuación original | Interpretación |
|---|---:|---:|---|---:|---|
| 0 | 146 | 5 | 06da8ade50 | 134 | Subóptima |
| 1 | 148 | 1 | 50ec17e84f | 132 | Subóptima |
| 2 | 136 | 1 | 23c3fc4dfd | 136 | Óptimo único |
| 3 | 138 | 2 | 687554f10a | Sin traza | Retorno previo |

La entrada contiene el segmento 3 del PCI 364 y se decodifica con PCI 365. La carga elegida en el segmento 2 es 23c3fc, con CRC b202 y valor recibido 4dfd. El síndrome ffff corresponde a dos puertos. El receptor informó 15 PRB, PHICH 0/0 y SFN 962. La elección se hace por segmento y el primer éxito bruto termina el recorrido del receptor original. Se puntuaron por separado los cuatro segmentos de la referencia, incluso tras una aceptación temprana.

En los 2304 segmentos con PCI incorrecto hay 1826 síndromes distintos, 2956 pares no ordenados de igual síndrome y una multiplicidad máxima de 24. Los segmentos comparten vectores y la serie tiene estructura determinista. Estos recuentos no justifican suponer ensayos independientes con síndromes uniformes ni extrapolar una tasa de falsos positivos en radio.

## Método y archivos

En un terminal de desarrollo MSVC x64, ejecutar primero `python -B solve.py` y después `python -B compare.py`. Se regeneran solo las salidas de este directorio. El árbol de fuentes original debe seguir disponible en la ruta guardada en el banco.

- `solve.py` verifica huellas y compila `exact.cpp` con /O2 en un directorio temporal. El programa no consulta el CRC. Usa Gold escalar, inversión del intercalado por orden de columnas, correlación entera de 480 símbolos y cierre exacto por cada uno de los 64 estados. Entre máximos conserva la menor palabra de 40 bits. El silencio da exactamente 2^40 rutas empatadas por segmento.
- Una segunda compilación temporal mantiene las opciones originales /Od y añade solo la escritura de los 40 bits tras tb_viterbi. `trace1093.txt` contiene únicamente los segmentos alcanzados. Se comprobó que los campos finales siguen siendo idénticos. Los fragmentos originales están sujetos a AGPL-3.0-or-later. `provenance.json` conserva las huellas, opciones y versiones de compilación.
- `compare.py` recodifica las 7744 palabras elegidas y las tres palabras observadas con índices circulares. Comprueba cada puntuación y aplica el CRC exclusivamente a la palabra ya elegida. `segments.jsonl` conserva cada segmento y `decisions.jsonl` cada comparación de campos. `comparison.json` incluye los resultados de 1092, 1093 y 1094, discrepancias completas, frecuencias resumidas y huellas de resultados.
