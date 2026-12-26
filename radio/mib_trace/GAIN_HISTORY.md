# Valores extremos a la entrada del decodificador

[Indicadores de pilotos y dispersión](ANGLE_RESULTS.md) · [Ensayo anterior con potencia](POWER_RESULTS.md)

Pregunta exploratoria previa al ensayo. Si la ecualización normaliza
cada par por su canal estimado, un canal débil podría amplificar
algunas componentes. Los indicadores D miden la dispersión antes de
cuantizar y mezclan la contribución de todos los pares. No permiten
por sí solos localizar el origen. El receptor conserva también
contadores de componentes limitadas a ±127 al generar los valores de
confianza para el decodificador (LLR). Estos valores no son las muestras
del conversor analógico.

## Qué permiten inferir los contadores existentes

Las series continuas CONFIRMHOLD y ANGLE tienen el mismo canal
temporal con piloto reservado tras la calibración. Se excluyen los
controles, las series intercaladas y el reinicio B4 vetado de ANGLE.
Los contadores GAP de cada reinicio incluyen su calibración, primeras
y segundas lecturas. Se verificó que el número de aceptaciones y
agotamientos coincide con la clasificación estricta de todas las
asignaciones fiables de ese reinicio. Contar una lectura con al menos
una componente recortada usando cb+cr para aceptaciones y cx para
agotamientos. ac y xc cuentan componentes individuales. az y xz
cuentan valores truncados a cero. Ningún signo de mensaje se exporta.

| Serie completa con calibración | Lecturas con recorte / fiables | Componentes recortadas / total | Ceros |
|---|---:|---:|---:|
| ANGLE aceptadas | 89/605 | 202/987360 | 34629 |
| ANGLE agotadas | 47/109 | 187/177888 | 7135 |
| CONFIRMHOLD aceptadas | 58/352 | 155/574464 | 19106 |
| CONFIRMHOLD agotadas | 32/55 | 162/89760 | 3253 |

En cada sesión y para cada resultado se conoce cuántas asignaciones
de cada clase pertenecen a la calibración. Si C lecturas tienen
recorte durante toda la sesión, n son de esa clase tras calibrar
y k lo son durante la calibración, su número posterior queda entre
max(0,C−k) y min(n,C). Se suman por separado los extremos por sesión.
No se atribuye un recorte concreto a una lectura individual.

| Sesión | Aceptadas tras calibrar | Con recorte | Agotadas tras calibrar | Con recorte |
|---|---:|---:|---:|---:|
| ANGLE A1 | 86 | 16–17 | 7 | 0–6 |
| ANGLE A2 | 95 | 8–12 | 1 | 0–1 |
| ANGLE A3 | 55 | 10–13 | 37 | 12–16 |
| ANGLE A4 | 92 | 8–11 | 2 | 0–2 |
| ANGLE B1 | 82 | 10–14 | 10 | 4–8 |
| ANGLE B2 | 86 | 6–9 | 10 | 2–7 |
| ANGLE B3 | 87 | 9–13 | 9 | 2–6 |
| ANGLE total | 583 | 67–89 | 76 | 20–46 |
| CONFIRMHOLD 1 | 89 | 5–12 | 7 | 4–5 |
| CONFIRMHOLD 2 | 72 | 16–24 | 22 | 16 |
| CONFIRMHOLD 3 | 85 | 9–10 | 6 | 0–6 |
| CONFIRMHOLD 4 | 87 | 9–12 | 9 | 1–5 |
| CONFIRMHOLD total | 333 | 39–58 | 44 | 21–32 |

En ANGLE al menos un 26,32 % de los fallos y a lo sumo un 15,27 %
de los aciertos contienen recorte. En CONFIRMHOLD las respectivas
cotas son 47,73 % y 17,42 %. Aun así hubo al menos 30 fallos de
ANGLE y 12 de CONFIRMHOLD sin recorte. Muchos aciertos presentaron
alguno. Los recuentos mezclan primeras lecturas y segundas, que
pueden usar la primera observación al combinarse. Una asociación en
estos registros no indica por sí misma que eliminar el recorte
recupere mensajes.

## Diferencia respecto a POWER

En la prueba de POWER se ponderaban los valores según la potencia
media del canal temprano, antes de que el trabajo posterior incorporase
los pilotos renovados en s4 y s8. El criterio falló y se conserva
ese resultado. La aplicación actual hace variar la estimación de
canal y la ganancia durante la lectura. Una comparación de fiabilidad
necesita considerar qué tabla de pilotos estaba vigente al ecualizar
cada símbolo y contar también los ceros que podría introducir el
nuevo peso. Los cambios de peso se aplican después de calcular la
dispersión. No cabe atribuirles por sí solos una disminución de D.

Se consultó solo como referencia conceptual la revisión local
AGPL-3.0-or-later de srsRAN 4G
`9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a`.
En [precoding.c](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/mimo/precoding.c#L698-L755)
se obtiene información del canal por salida de diversidad.
En [pdsch.c](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/phch/pdsch.c#L505-L601)
se usa cuando está habilitada, con referencia al máximo y valores
discretizados. Aquí se investiga una escala relativa a la media de
los pares usados con el mismo estado de canal antes de discretizar.
No se ha trasladado esa rutina a la placa.
