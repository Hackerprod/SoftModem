# PRISM · Lecturas discordantes de la serie anterior

[Datos de BUOY](BUOY_RESULTS.md) · [Protocolo fijado](PRISM_PROTOCOL.md)

Análisis retrospectivo sobre las cinco sesiones principales admitidas
de BUOY. Se conserva íntegro el veto sobre las tres restantes. No
mezclar estas comparaciones con el conjunto nuevo de PRISM.

## ¿Qué se observa en el otro inicio de la misma captura?

Las dos rutas vieron los mismos datos de radio. En 245 de las 400
comparaciones cambió el inicio. Cuando solo una recibió la asignación
también leyó correctamente el bloque completo en las 13 ocasiones.
Separar las dos causas observables de ausencia en la otra ruta.
T11 y L corresponden únicamente a la ruta que obtuvo la asignación.

| Recibe | En la otra ruta | Ocasiones | Igual decisión | Igual máscara | T11 mediano | L mediana |
|---|---|---:|---:|---:|---:|---:|
| Solo B | Candidato único discrepante | 4 | 0 | 4 | 0,59905 | 0,34872 |
| Solo B | Máscara vacía | 5 | 5 | 0 | 0,55640 | 0,38694 |
| Solo A | Candidato único discrepante | 4 | 0 | 4 | 0,49765 | 0,34974 |

En las ocho ausencias por discrepancia, la correlación normalizada
de la ruta que leyó el mensaje fue mayor en seis. También el margen
fue mayor en seis. Entre las otras cinco ausencias fue mayor en tres
y el margen en cuatro. Una regla que solo escogiera la ruta con
mayor valor de ambos perdería A1 PH18, A4 PH47 y B3 PH96.

| Sesión | PH | Ruta que leyó | Mérito y margen de esa ruta | Mérito y margen de la otra |
|---|---:|---|---|---|
| A1 | 18 | B | 0,2687 / 0,1810 | 0,3508 / 0,6165 |
| A4 | 47 | A | 0,0756 / 0,2550 | 0,1226 / 0,2612 |
| B3 | 96 | B | 0,3120 / 0,2707 | 0,3647 / 0,4370 |

En 377 ocasiones ambas rutas recibieron la asignación y en diez
faltó en las dos. De estas diez, en nueve eligieron el mismo
formato discrepante con el único candidato del barrido. En cuatro
de las nueve cambió el inicio y en cinco se mantuvo. En la décima
cambió el inicio, discreparon las decisiones y no hubo candidato
en ninguna ruta.

Se distingue una pérdida que persiste con la misma elección de
formato y otra que coincide con un cambio en esa elección. Por sí
sola, la coincidencia con un candidato no demuestra decodificación.
El contenido de los bloques y las muestras no se guardaron.
