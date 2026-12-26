# Contraste de sincronización en SF5

Se confirmó información básica LTE en 6 de las 12 órdenes principales y en ninguno de los dos controles. Las 36 capturas completas de SF5 se pudieron comparar con los tres predictores. O corresponde al nominal operativo, A añade deriva y B añade deriva y omite el descuento de 2100 ciclos. Cada rama utiliza las mismas muestras, frecuencia inicial y ventana de búsqueda. El ensayo conserva la decisión operativa original.

- En 21 capturas el pico de sincronización primaria no alcanzó el mínimo. En las otras 15 no se confirmó la sincronización secundaria. No hubo referencias PSS/SSS elegibles.
- Ninguna rama logró bloqueo del prefijo cíclico. Esto impide declarar un ganador con el [criterio previsto](plan_original.json).
- De las 36 capturas, 32 se clasificaron como SF5 mediante CRS. En estas 32 B redujo el error absoluto respecto a A. El residual firmado mediano pasó de −133 a +1 muestras. La coherencia máxima fue 0,586 y no se alcanzó la condición para evaluar CFI.
- Las consultas a Monogoto tras cada orden devolvieron cero eventos. El ensayo fue de recepción pasiva.

En [ensayos.json](ensayos.json), `sf5ref` registra total, señal débil, identificación ausente, otra celda, otra subtrama y coincidencia. `sf5branch` registra elegibles, elegibles con referencia y exclusiones por ajuste. O, A y B informan bloqueos y éxitos con referencia. No se guardan identidades de red.

Para compilar, aplica `overlay` a NoModem en la revisión `c47d28d62d4e1b0a96826e987c8fd857d81acecb`. Compila `apps/cell_scan` para ESP32-S3 con ESP-IDF 5.5.3. La imagen guardada es solo la aplicación.
