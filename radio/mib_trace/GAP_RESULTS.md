# ESP32-S3 · Del control al CRC de SIB1

## Alcance

Dos ensayos ABCD en placa con propuestas de Astra, revisión de Sol, generadores de Luna y auditoría independiente de Sol. [Protocolo](GAP_PROTOCOL.md) y [antecedentes](FULL_**PASS de repetibilidad de recuperaciones.** Se exigieron dos reinicios con recuperación por serie. En A fueron cuatro (1, 5, 7 y 9) y en B dos (7 y 8). El incremento sobre exactamente las mismas asignaciones fue de 24/187 a 38/187 (12,83 % a 20,32 %). Son 14 mensajes adicionales sobre 163 fallos iniciales, 8,59 % recuperado. La tasa relativa de éxito aumentó un 58,3 %. Solo B8 pasó de cero a algún SIB1. La cobertura de reinicios pasó de 8/18 a 9/18.

| Serie | Programadas y capturadas | Asignaciones | Primeras cuatro | Recuperadas | Total UPER | Agotadas |
|---|---:|---:|---:|---:|---:|---:|
| A | 84 | 80 | 15 | 10 | 25 | 55 |
| B | 108 | 107 | 9 | 4 | 13 | 94 |

En A3 y A8 hubo confirmaciones PBCH, pero cero aciertos en el sondeo a otra tasa (hits40). El receptor no programó SI porque exige al menos uno. Se conservan ambos reinicios. Ninguna de las 192 oportunidades programadas se perdió. Hubo 191 inferencias CFI 1 y ningún control positivo. PCFICH individual se abstuvo en ambas ramas. En conjunto con el primer ensayo son 407 inferencias de 408 oportunidades.

Primer éxito por llamada en A y B, respectivamente, 0/2/6/7/6/2/1/1 y 0/3/3/3/0/4/0/0. Sin errores previos, uniformes ni discrepancias de interpretación. Hubo recorte en 1/24 tempranos, 0/14 recuperados y 31/149 agotados. Los otros 118 agotados muestran que eliminar el recorte no bastaría para explicar todos los fallos. No se ha medido la saturación analógica ni se ha aislado la causa física.

Las medianas de sesión fueron 5,18 y 5,54 s en el primer ensayo y 6,15 y 5,37 s en el ampliado. Incluyen adquisición, no miden el coste incremental. Las llamadas pasaron de 729 a 1.350 sobre los mismos 187 bloques. Sol D verific? independientemente ambas series. De 29 comparaciones de mensajes, 28 fueron id?nticas y una vari? solo en la hipertrama. No se deduce una mejora por segundo. El ensayo de ocho llamadas se conserva como variante experimental. Para evaluar rendimiento continuo hace falta medir el tiempo de decodificación por bloque y cuántas ocasiones ulteriores se omiten al programar la siguiente captura. No se modificó el receptor de uso habitual..md). Receptor de difusión pública únicamente. No hubo transmisiones, registro, credenciales, almacenamiento de muestras ni exportación de mensajes o valores de la celda. Se verificó RX_ONLY y se compararon los símbolos de radio enlazados contra full_hyper. Se preservaron binarios y contadores agregados. Los dos experimentos son secuenciales. No se emparejan capturas de reinicios distintos.

## 1. Localización de los fallos

El contador original de asignaciones aumenta antes de verificar la capacidad y antes de entrar en PDSCH. En el ciclo anterior hubo 430 asignaciones sin CRC entre 491. De las 430, 307 pertenecían a sesiones sin un solo éxito. Los registros anteriores no distinguían las causas y estos resultados nuevos no las atribuyen retrospectivamente.

- A. 14/103 asignaciones aceptadas en 6/9 reinicios. 89 agotaron el límite. Primer éxito por llamada 0, 6, 5 y 3.
- B. 5/106 en 3/9 reinicios. 101 agotaron el límite. Primer éxito por llamada 0, 1, 0 y 4.
- De 216 oportunidades, 7 no tuvieron asignación ordinaria. Las 209 restantes llegaron al decodificador. Cero errores previos o de inicio, cero decisiones uniformes en 817 llamadas. Se procesaron los 341.088 valores blandos previstos, sin cortes de símbolo detectados, ventanas FFT parciales ni valores no finitos. Los 19 CRC aceptados superaron UPER. Esto sitúa la pérdida observable al agotar el decodificador. No garantiza que la asignación ni las entradas de radio fuesen correctas.
- Las dos ramas PCFICH directas se abstuvieron en 216/216. CFI 1 inferido en 216/216 con control vacío. Sigue siendo una inferencia interna.
- En los 9 reinicios mixtos, mediana de la diferencia de ceros cuantizados (aceptado menos agotado) +0,264 puntos porcentuales. El signo cambió entre series. La diferencia mediana de recortes fue −0,0245 puntos. Hubo 0/31.008 recortes en aceptados y 154/310.080 en agotados. Sumando por reinicio el exceso de bloques agotados sobre recortes, con mínimo cero, al menos 96/190 fallaron sin recorte. Este recorte numérico no mide saturación del convertidor de radio.

## 2. Contraste emparejado del presupuesto de decodificación

La implementación local de srsRAN alterna los dos decodificadores en llamadas sucesivas. Ver components/lte_phy/turbodecoder.c y third_party/srsran/include/srsran/phy/fec/turbo/turbodecoder_iter.h del árbol de NoModem indicado en el informe anterior. Cuatro llamadas equivalen a dos vueltas completas. Se conservaron las primeras cuatro y solo se continuó con las mismas entradas y estado si no aparecía un CRC válido. El control de contenido uniforme y el CRC se mantuvieron. Cada aceptación se vinculó a su resultado UPER. La clase de recuperación abarca las llamadas 5 a 8.

RESULTS

## Reproducción

Usar el entorno y revisión del informe anterior, ESP-IDF 5.5.3, y una carpeta temporal nueva con rebuild_gap.ps1 -Repo <repo> -Stage <stage>. Añadir -Eight para la segunda variante. El recolector usa archivos nuevos, sin sobreescritura. Los nombres de imagen esperados son gap.bin y gap8.bin. La auditoría se ejecuta con Python sin optimizaciones.

~~~text
python -B audit_full.py gap.bin gap_a.json gap_b.json
python -B audit_gap.py gap.bin gap_a.json gap_b.json
python -B audit_full.py gap8.bin gap8_a.json gap8_b.json
python -B audit_gap.py gap8.bin gap8_a.json gap8_b.json
python -B report_gap.py
~~~

## Todas las sesiones

Los segundos corresponden a la sesión medida por el recolector y no al tiempo de cómputo por bloque. El guion marca mediciones no previstas en el primer ensayo.

| Serie | Reinicio | s | Intentos | CFI inferido 1 | Asignaciones | UPER 1-4 | UPER 5-8 | Agotados | Con recorte 1-4 / 5-8 / agotado |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| gap_a | 1 | 5.72 | 12 | 12 | 11 | 1 | - | 10 | - / - / - |
| gap_a | 2 | 5.42 | 12 | 12 | 12 | 2 | - | 10 | - / - / - |
| gap_a | 3 | 5.13 | 12 | 12 | 10 | 0 | - | 10 | - / - / - |
| gap_a | 4 | 5.01 | 12 | 12 | 11 | 0 | - | 11 | - / - / - |
| gap_a | 5 | 5.38 | 12 | 12 | 12 | 3 | - | 9 | - / - / - |
| gap_a | 6 | 5.12 | 12 | 12 | 12 | 2 | - | 10 | - / - / - |
| gap_a | 7 | 5.18 | 12 | 12 | 12 | 5 | - | 7 | - / - / - |
| gap_a | 8 | 6.61 | 12 | 12 | 11 | 1 | - | 10 | - / - / - |
| gap_a | 9 | 5.1 | 12 | 12 | 12 | 0 | - | 12 | - / - / - |
| gap_b | 1 | 5.69 | 12 | 12 | 12 | 3 | - | 9 | - / - / - |
| gap_b | 2 | 5.65 | 12 | 12 | 12 | 0 | - | 12 | - / - / - |
| gap_b | 3 | 5.54 | 12 | 12 | 12 | 0 | - | 12 | - / - / - |
| gap_b | 4 | 5.56 | 12 | 12 | 12 | 1 | - | 11 | - / - / - |
| gap_b | 5 | 5.52 | 12 | 12 | 12 | 1 | - | 11 | - / - / - |
| gap_b | 6 | 5.83 | 12 | 12 | 12 | 0 | - | 12 | - / - / - |
| gap_b | 7 | 4.97 | 12 | 12 | 12 | 0 | - | 12 | - / - / - |
| gap_b | 8 | 5.5 | 12 | 12 | 12 | 0 | - | 12 | - / - / - |
| gap_b | 9 | 5.51 | 12 | 12 | 10 | 0 | - | 10 | - / - / - |
| gap8_a | 1 | 5.49 | 12 | 12 | 12 | 4 | 4 | 4 | 0 / 0 / 0 |
| gap8_a | 2 | 6.15 | 12 | 12 | 12 | 0 | 0 | 12 | 0 / 0 / 1 |
| gap8_a | 3 | 13.89 | 0 | 0 | 0 | 0 | 0 | 0 | 0 / 0 / 0 |
| gap8_a | 4 | 5.21 | 12 | 12 | 11 | 0 | 0 | 11 | 0 / 0 / 2 |
| gap8_a | 5 | 6.59 | 12 | 12 | 10 | 2 | 1 | 7 | 0 / 0 / 0 |
| gap8_a | 6 | 6.36 | 12 | 12 | 12 | 0 | 0 | 12 | 0 / 0 / 3 |
| gap8_a | 7 | 6.07 | 12 | 11 | 11 | 4 | 2 | 5 | 1 / 0 / 2 |
| gap8_a | 8 | 14.05 | 0 | 0 | 0 | 0 | 0 | 0 | 0 / 0 / 0 |
| gap8_a | 9 | 5.87 | 12 | 12 | 12 | 5 | 3 | 4 | 0 / 0 / 4 |
| gap8_b | 1 | 5.42 | 12 | 12 | 12 | 0 | 0 | 12 | 0 / 0 / 6 |
| gap8_b | 2 | 4.76 | 12 | 12 | 12 | 0 | 0 | 12 | 0 / 0 / 0 |
| gap8_b | 3 | 5.3 | 12 | 12 | 12 | 1 | 0 | 11 | 0 / 0 / 2 |
| gap8_b | 4 | 6.65 | 12 | 12 | 12 | 0 | 0 | 12 | 0 / 0 / 3 |
| gap8_b | 5 | 5.26 | 12 | 12 | 12 | 2 | 0 | 10 | 0 / 0 / 0 |
| gap8_b | 6 | 5.37 | 12 | 12 | 12 | 3 | 0 | 9 | 0 / 0 / 3 |
| gap8_b | 7 | 6.66 | 12 | 12 | 12 | 3 | 3 | 6 | 0 / 0 / 1 |
| gap8_b | 8 | 6.0 | 12 | 12 | 11 | 0 | 1 | 10 | 0 / 0 / 2 |
| gap8_b | 9 | 5.21 | 12 | 12 | 12 | 0 | 0 | 12 | 0 / 0 / 2 |

