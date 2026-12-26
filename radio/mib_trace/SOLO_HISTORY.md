# Antes de SOLO · Cambios de calidad dentro de las parejas

[Sesiones originales](PILOT_SESSIONS.md) · [CONFIRM](CONFIRM_RESULTS.md) · [CONFIRMHOLD](CONFIRMHOLD_RESULTS.md)

Se analizaron seis series ya registradas antes de elegir el diseño de
la prueba en sombra. Solo se evalúa la ruta temporal con promedios y
renovación en s4 y s8. Se mantienen las exclusiones previas, los
controles técnicos no se mezclan y se usan exclusivamente las parejas
en las que se confirmó una suma. Se desconoce si la segunda por sí
sola habría dado un resultado válido.

La pregunta es si una segunda observación aparentemente más limpia
también aparece en sumas fallidas. Se compara con su propia primera
lectura. El cambio de fase y RV entre ambas es parte del diseño.
D3 en esta tabla significa que D0, D1 y D11 disminuyen estrictamente.
T3 significa que T01, T23 y T11 aumentan estrictamente.

| Serie | Sumas válidas | Fallidas | D3 en válidas | D3 en fallidas | D3 y T3 en válidas | D3 y T3 en fallidas |
|---|---:|---:|---:|---:|---:|---:|
| SCRATCH | 47 | 2 | 17 | 1 | 3 | 0 |
| BALANCE | 51 | 8 | 18 | 3 | 5 | 0 |
| BOUNDARY | 48 | 9 | 19 | 2 | 4 | 0 |
| TONE | 12 | 0 | 8 | 0 | 2 | 0 |
| CONFIRM | 34 | 9 | 19 | 2 | 3 | 2 |
| CONFIRMHOLD | 27 | 1 | 14 | 1 | 2 | 1 |
| Total | 219 | 29 | 95 | 9 | 19 | 3 |
| Fases 0 y 4 | 105 | 11 | 55 | 1 | 12 | 0 |
| Fases 2 y 6 | 114 | 18 | 40 | 8 | 7 | 3 |

Tres sumas fallaron aun cuando las seis medidas mejoraron en la
segunda. Las tres proceden de dos reinicios en las fases 2 y 6.
Corresponden al reinicio 2 de CONFIRM en PH42–43 y PH68–69 y al
reinicio 2 de CONFIRMHOLD en PH98–99. En 15 de los 29 fallos disminuyó
D11. La mejora de los seis indicadores también ocurrió en 19 sumas
válidas. No hay base para descartar la primera lectura aplicando esta
regla sin conocer el resultado de la segunda aislada.

## Método reproducible

Partir de las 28 sesiones verificables de las cuatro primeras series
con las exclusiones y definiciones de campos de PILOT_SESSIONS.md.
Aplicar a CONFIRM y CONFIRMHOLD las definiciones de BOUNDARY.
Se añaden ocho y cuatro reinicios respectivamente. Para cada fila
evaluada, tomar los índices pares i a partir de PH8 y la segunda i+1.
Exigir que span.b indique el temporal con promedio, que join.used en
i+1 esté activo, que las dos asignaciones sean de confianza y que la
primera no haya sido aceptada. El desenlace es join.accepted en i+1.
Se comparan las magnitudes T y D después de ecualizar cada observación
y antes de sumar. El numerador exige que todas las diferencias de
cada grupo tengan el signo previsto. No se imputan resultados de
lecturas aisladas ni se extrapolan estas frecuencias a otros ensayos.


## Transiciones cercanas entre lectura inicial aceptada y fallida

Comprobación descriptiva adicional sobre los mismos archivos. Interesa
distinguir un cambio de calidad dentro del barrido de una mera diferencia
de nivel medio entre reinicios. Se tomaron las primeras lecturas de
parejas vecinas con índices i−2 e i. Exigir en ambas el método temporal
con promedio, asignación fiable, misma sesión, misma fase, RV, rb, nr,
K y CFI. Los dos intervalos intermedios debían ser positivos de dos
pasos. Nunca saltar un hueco para buscar otra lectura válida.

Se encontraron 518 comparaciones consecutivas, con 322 casos de dos
aciertos, 69 de dos fallos y 127 de cambio de desenlace. En estos
últimos hay 34 sesiones representadas. La tabla cuenta en cuántos
cambios la T fue mayor o la D menor en el lado que pasó el CRC y la
validación completa. No hubo empates en estas seis magnitudes.

| Sentido | Cambios | T01 | T23 | T11 | D0 | D1 | D11 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Acierto a fallo | 63 | 29 | 28 | 36 | 51 | 54 | 54 |
| Fallo a acierto | 64 | 36 | 34 | 33 | 49 | 50 | 49 |
| Total | 127 | 65 | 62 | 69 | 100 | 104 | 103 |

La magnitud de la coherencia de los pilotos crudos de s7 favoreció al
acierto en 69 de los 127 cruces. Su proyección real usando el coseno
del ángulo crudo de esa misma observación también favoreció al acierto
en 69. El ángulo está registrado en milirradianes. La proyección no se
aplicó a pilotos de otras zonas o estimadores.

En las 32 transiciones de CONFIRMHOLD, D1 favoreció al acierto en 27
y T11 en 19. Se conserva el resultado de cadencia de ese ensayo. Hay
lecturas compartidas entre transiciones y las comparaciones usan
observaciones anteriores. No se usan para decidir si una lectura se
acepta ni para anticipar si la suma ayuda.
