# PRISM · Diferencia de ecualización que se puede medir

Comparación de fuentes previa al ensayo. No sustituye una medición
en las mismas muestras y no cambia el receptor.

La ruta de PCFICH de [srsRAN 4G, pcfich.c, líneas 178 a 196](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/phch/pcfich.c#L178-L196)
pide diversidad sin ponderación de fiabilidad adicional para múltiples
puertos. En [precoding.c, líneas 762 a 783](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/mimo/precoding.c#L762-L783),
con cuatro puertos se llega a la
[rama genérica, líneas 447 a 479](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/mimo/precoding.c#L447-L479).
Allí, en cada grupo de cuatro posiciones, los puertos 0 y 2 toman la
estimación en la primera y los puertos 1 y 3 en la tercera. Es el
primer elemento de cada pareja. La normalización usa la energía
de esas estimaciones. Los canales ya han sido estimados por otras
etapas. Esta observación no describe directamente los pilotos brutos.

En el archivo generado de BUOY, dl_rar.c, pcfich_from_grid desde 2227
llama a sfbc_fstd desde 2429. En esta rama se suman dos estimaciones
interpoladas de cada puerto, una en cada posición de la pareja.
sfbc_soft desde 2401 normaliza usando la energía de las sumas. Salvo
el factor de escala común y la protección frente a energía baja, esta
estructura corresponde al promedio del canal de las dos posiciones.
Si ambas estimaciones coinciden, una escala común positiva no cambia
el orden de las tres correlaciones ni la dispersión de magnitudes.
Con un canal variable, los cocientes pueden cambiar de una pareja a
otra. Estos dos hechos delimitan una hipótesis comprobable. Una
correlación mayor con una palabra no garantiza que se recibió esa
palabra.

La nueva observación de C y D conserva la decisión original. Por
tanto este ciclo no evalúa todavía el efecto de cambiar la forma de
combinar las dos estimaciones ni reproduce el estimador de srsRAN.

## Procedencia

Referencia consultada en GitHub mediante lectura de archivos.
Revisión 9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a de srsRAN 4G,
licencia AGPL-3.0-or-later. Blobs de Git de pcfich.c
329b8661530e7795abf5e6d6a481e22143748399 y precoding.c
bd6dabe15637c2eb51887b45c348a1f2fc8b0059. Sin incorporar código de esa revisión.
La [procedencia del código preexistente](FOCAL_INTEGRITY.md) se
mantiene, incluida la base NoModem.
