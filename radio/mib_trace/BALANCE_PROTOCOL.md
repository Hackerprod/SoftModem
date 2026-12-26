# BALANCE · Aciertos y fallos con el mismo peso por reinicio

Astra A y Sol B. Fase diagnóstica independiente con receptor físico,
difusión pública y agregados anónimos. [SCRATCH](SCRATCH_RESULTS.md)
mantiene su fallo, sin sustituciones, selección ni habilitación de
SCRATCHHOLD. Los datos previos son exploratorios y no entran en el
nuevo contraste.

## Pregunta y recuento

¿Una mejor predicción de pilotos de s11 o una menor dispersión tras
ecualizar las componentes finales distingue con mayor frecuencia
la primera lectura correcta de un fallo comparable?

Una única serie de ocho reinicios, orden 23232323 e inversión 00111100,
mismo firmware scratch.bin, SHA-256
`B5F9894EDAC7B398454A369F87071F837552FAAB94E1B6AEA75D66A858371083`.
Se mantienen las 8 observaciones de calibración y las 44 parejas por
reinicio de [SPAN](SPAN_PROTOCOL.md). No se repite ningún intento.
No se captura contenido, no se emplean credenciales ni se transmite.
Cada método tiene 22 primeras lecturas por reinicio. Separar aciertos,
fallos con asignación de confianza y lecturas sin esa asignación.

Por reinicio y método, tomar solo las primeras lecturas con asignación
fiable, sin combinar, dentro de cada estrato de fase, versión de
redundancia, bloque inicial, ancho, K y CFI. Formar todos los cruces
acierto contra fallo dentro del estrato. T11 mayor favorece el acierto,
D11 menor lo favorece. Hay cinco categorías excluyentes, ambos, solo
pilotos, solo dispersión, ninguno o empate si cualquiera iguala. Calcular
(solo dispersión − solo pilotos) dividido por el total de cruces del
estrato, incluidos los empates. Mediar dando el mismo peso a todos los
estratos que contienen ambos desenlaces, incluidos aquellos con todos
los cruces empatados. Mediar después con el mismo peso por reinicio y
por separado en cada método. Si falta algún reinicio, la media de ocho
queda N/D y se informa aparte la media descriptiva de los n disponibles.
T23 y D1, T01 y D0 son comparaciones secundarias. Los cruces reutilizan
observaciones y no constituyen ensayos independientes. Ningún umbral,
algoritmo de recepción ni decisión depende de estos resultados.

## Integridad del experimento

Exigir los controles de [SCRATCH](SCRATCH_PROTOCOL.md) y SPAN por
separado de las métricas de calidad. Ocho sesiones completas, 768
inspecciones por cada hipótesis de subtrama, 1.536 paquetes Y1,
32 sondeos con los vetos originales y 760 intervalos de dos pasos
con tiempo positivo. Registrar los tiempos reales. El lector hereda
las mismas validaciones. Solo observa localmente el resultado del
analizador y conserva contadores anónimos de fallo, sin guardar las
líneas, reintentar, reparar ni cambiar la excepción. Las longitudes
corresponden a la entrada del analizador, no a los bytes en el cable.
Ensayar equivalencia de resultados y errores en memoria antes de la
serie física. El lector original collect_broadcast.py tiene SHA-256
`4C9EB3FFF889F411DE194D3AA01817F6481DCE8AFA8FE52AC50E93E71CBB6790`.
