# PBCH · Instrumentación de la ecualización en PC

## Decisión de privacidad

Astra identificó el punto de captura y Sol autorizó únicamente el banco aislado de PC. En D:/SkynetScratch/mcrx01, components/esp_sdr/CMakeLists.txt excluye esp_sdr_tx.c del componente. Sin embargo, esp_sdr.c activa el PHY y main/rx_scan.inc en las líneas 58–65 adquiere un bloque de muestras antes de comprobar que se trate de PBCH. El código revisado no garantiza que la adquisición contenga solo difusión pública ni acredita por sí solo la ausencia de emisiones físicas. No se abrió el puerto, no se grabaron señales físicas y no se usaron datos de abonados, credenciales ni ubicaciones. MicroCore quedó sin cambios y se comprobaron las huellas de la aplicación y de la copia GPS.

## Qué se ejecutó

Luna instrumentó en un directorio temporal la selección de posiciones, la interpolación y la ecualización de dl_rar.c. Se usaron los 1936 casos congelados, con 648 entradas en la rama de un puerto y 644 en cada rama de dos y cuatro puertos. El banco inyecta una cuadrícula sintética de cuatro símbolos con canales planos conocidos. La referencia resuelve el sistema complejo por determinantes. Se conservaron los parámetros del receptor y los criterios anteriores.

| Comprobación | Resultado |
|---|---:|
| Posiciones por símbolo | 48, 48, 72, 72 |
| Posiciones coincidentes | 464640/464640 |
| Valores reales de salida iguales al control y a los originales | 929280/929280 |
| Segmentos con la misma puntuación, palabra y número de óptimos que la referencia previa | 7744/7744 |
| Primeras decisiones coincidentes entre implementaciones | 1936/1936 |
| Decisiones acordes al resultado esperado del vector | 1935/1936 |

La salida real del ecualizador llegó a ambos decodificadores en los 1936 casos. No se redondearon valores. La representación textual solo equipara los dos signos del cero. El compilador volvió a emitir dos advertencias C4244 en la parte final del código C original.

## Éxitos y fallos

| Control | Resultado observado |
|---|---|
| Válidos | 576/576 aceptados con todos los campos esperados |
| Identidad de celda incorrecta en la secuencia Gold | 575/576 rechazados |
| CRC alterado | 576/576 rechazados |
| Ancho reservado | 192/192 descartados al evaluar usable |
| Contenido cero | 12/12 rechazados |
| Silencio | 4/4 rechazados |

**Primera discrepancia frente a la expectativa.** En 1093 ambos aceptaron el segmento 2 cuando se esperaba rechazo. La señal y las posiciones reproducen el banco anterior. La diferencia se manifiesta en la decisión de aceptar la palabra bajo una identidad incorrecta. No apareció divergencia nueva entre implementaciones en las etapas comparadas. La [auditoría anterior](../reference/REPORT.md) documenta diferencias internas de puntuación en los segmentos 0 y 1 rechazados y un óptimo único compartido en el segmento 2 aceptado.

**Primera discrepancia física indeterminada.** Faltan los elementos originales anteriores a la ecualización y sus salidas por bloque. No se reprodujeron adquisición, FFT, estimación real de canal, selección automática de puertos ni variación de canal. Las posiciones se fijaron según la identidad usada al decodificar, de modo que el negativo comprueba solo el cambio de secuencia. No se concluye que la ecualización real esté libre de errores ni que el caso 1093 explique las pérdidas físicas.

[Instrucciones y alcance](README.md) · [Resultados por caso](cases.jsonl) · [Huellas y resumen](report.json) · [Banco](bench.py). No se inició otra fase.

**D de Sol**. PASS de ecualización sintética y FAIL de rechazo universal de PCI incorrecto. Reproducción byte por byte de cases.jsonl y report.json en temporales. Verificación independiente de los 1936 casos con matrices reales y del paso efectivo de las muestras a ambos decodificadores.
