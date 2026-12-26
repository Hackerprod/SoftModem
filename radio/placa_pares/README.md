# Control de recepción SF0 y SF5

Se ensayaron seis órdenes principales y dos controles. Tres órdenes permitieron comparar ambas subtramas, con representación de ambas sintonías. Ningún control confirmó información básica. En las órdenes principales hubo 24 capturas SF0 y 18 SF5 dentro de la ventana común de 0 a 40 microsegundos. No hubo errores.

| Capturas | Referencia PSS/SSS válida | Bloqueo del prefijo cíclico | Pico máximo |
|---|---:|---:|---:|
| SF0 totales | 24/24 | 0/24 | 0,879 |
| SF0 con MIB válido | 6/6 | 0/6 | 0,879 |
| SF5 en órdenes comparables | 0/18 | 0/18 | 0,416 |

Las seis capturas con MIB válido son un subconjunto del primer grupo. En las tres órdenes con ambas fases se observaron 6/6 referencias válidas SF0 frente a 0/18 SF5. El detector de prefijo cíclico puede fallar aun cuando se recupera información válida. Su fallo aislado no acredita ausencia de señal. Se conservan los umbrales de la ruta de decisión.

Los campos `sfdiag0`, `sfdiag0v` y `sfdiag5` registran capturas totales, elegibles, pico máximo, referencias válidas, bloqueos y coincidencias entre ambos indicadores. [Plan](plan_original.json) y [mediciones](ensayos.json).

Para reproducir el firmware aplica `overlay` a NoModem en la revisión `c47d28d62d4e1b0a96826e987c8fd857d81acecb` y compila `apps/cell_scan` para ESP32-S3 con ESP-IDF 5.5.3. La imagen es solo la aplicación.
