# Banco PBCH fuera de línea

Se compararon 1936 casos de símbolos ideales a la entrada de la etapa de decodificación. **Una discrepancia reproducible** apareció entre los 576 controles con PCI incorrecto. El índice 1093 corresponde a una señal con PCI 364, carga útil 71b400, un puerto y segmento 3. Al usar PCI 365, el código devolvió éxito en el segmento 2 con 15 PRB, PHICH 0/0, SFN 962 y dos puertos. La política de una sola lectura la consideró utilizable. La repetición en un proceso nuevo produjo los mismos campos.

| Grupo | Casos | Éxito bruto | Utilizables | Discrepancias |
|---|---:|---:|---:|---:|
| Válidos | 576 | 576 | 576 | 0 |
| PCI incorrecto | 576 | 1 | 1 | 1 |
| CRC alterado | 576 | 0 | 0 | 0 |
| Ancho reservado 6 o 7 | 192 | 192 | 0 | 0 |
| Carga útil cero | 12 | 0 | 0 | 0 |
| Silencio | 4 | 0 | 0 | 0 |

Los casos reservados devolvieron nprb igual a -1. La cola real descarta las cargas de valor cero antes de devolver éxito. Un resultado utilizable aislado no demuestra confirmación interbloque. El banco omite la captura RF, la sincronización, la estimación del canal y la demodulación. La proporción de discrepancias describe únicamente este conjunto determinista.

## Reproducción

En un terminal de desarrollo de Visual Studio x64, ejecutar `python -B verify.py` en este directorio. Verifica las huellas y compara todos los campos de las 1936 lecturas con los resultados originales. Después repite cada discrepancia en un proceso independiente. El éxito de esta comprobación indica reproducibilidad, incluso para la discrepancia.

- `protocol.json` registra las huellas del generador y los vectores antes del ensayo. `vectors.py` crea los archivos exclusivamente si no existen. La referencia utiliza CRC-HQX, índices circulares, inversión de cinco bits con XOR de uno y una secuencia Gold escalar.
- `vectors.jsonl` contiene las entradas y expectativas. `results.jsonl` conserva cada resultado con el mismo índice de base cero. `summary.json` registra las fuentes, los intervalos de líneas, el entorno, las huellas, los recuentos y todas las discrepancias.
- `run.py` es el ejecutor original. Vuelve a generar los informes y devuelve código 1 cuando hay discrepancias. Para conservar el registro original, usar `verify.py`.

Se usó MSVC 19.44.35229 x64 con /std:c11 /Od /W4. El compilador comunicó dos advertencias C4244 en el código extraído. La traducción temporal conserva los fragmentos originales de dl_rar.c, sequence.c, dl_decode.h, sequence.h y confirmation.h. Los avisos de procedencia indican AGPL-3.0-or-later. El pin cc8f48a78464c4f1ac70201073279296caa827fd de UPSTREAM.txt identifica las cabeceras srsRAN. Las huellas individuales identifican el código local realmente ejecutado.
