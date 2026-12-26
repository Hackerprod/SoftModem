# Pilotos suavizados sobre las mismas muestras

[Protocolo previo](SMOOTH_PROTOCOL.md) · Datos físicos (`smooth.json`, archivo local)

Se iniciaron ocho reinicios. Los números 1 y 8 pasaron la comprobación
inicial a otra tasa de muestreo. En cada uno de los seis restantes el
MIB se confirmó, pero las dos comprobaciones de sincronismo a 40 MS/s
quedaron por debajo de 0,25. Ninguno de esos seis produjo una observación
que permita medir la calidad de pilotos de SIB1.

## Calidad con los mismos símbolos

Se conservaron 166 asignaciones fiables posteriores a la calibración.
Cada fila usa exactamente la misma FFT y los mismos datos en A y B.
En B se usó la media ponderada de cada piloto interior con sus vecinos
del mismo puerto. Los pilotos de los extremos se preservaron. T01 mide
cómo concuerda la estimación temprana con los pilotos posteriores de los
puertos 0 y 1, que quedaron fuera del filtro. Las diferencias se calcularon
por asignación antes de tomar la mediana.

| Reinicio | Asignaciones | ΔD0 | ΔD1 | ΔT01 | Mejoran las tres en una misma asignación |
|---|---:|---:|---:|---:|---:|
|1|80|−0,03050|−0,02715|+0,10290|62|
|8|86|−0,03230|−0,02765|+0,04970|55|

B redujo D0 en 147/166, redujo D1 en 143/166 y aumentó T01 en
139/166. Coincidieron las tres mejoras en 117/166. Estas repeticiones
dentro de dos reinicios tienen dependencia temporal.

## Lecturas de SIB1

Solo la estimación preasignada intervino en la decisión de cada pareja.
Los resultados de decodificación proceden de parejas intercaladas, por
lo que no se puede decir qué CRC habría dado el otro método en la misma
captura. Las dos ventanas observadas sumaron 190 intervalos de dos pasos
entre 39,999742 y 40,000004 ms.

| Reinicio | Parejas A y B sobre 22 | Lecturas A y B sobre 44 |
|---|---:|---:|
|1|17 y 22|17 y 30|
|2 a 7|0 y 0 por reinicio|Sin barrido|
|8|19 y 21|22 y 32|

En las oportunidades observadas fueron **36/44 frente a 43/44 parejas**
y 39 frente a 62 lecturas, con 82 y 84 asignaciones. Las primeras
lecturas sin suma aportaron 7 y 24 aciertos. Entre los dos reinicios,
las primeras lecturas B válidas tuvieron medianas D0 de 0,378 y 0,358,
frente a 0,431 y 0,386 en los fallos. En A el sentido se invirtió en
el octavo reinicio, por lo que no se adopta un filtro por D0.

**Selección fallida.** El denominador previsto es 176 parejas por grupo,
la ventaja fue siete y solo dos reinicios aportaron una victoria. La
cobertura de los intervalos fue de 190/760. Se mantuvo el requisito
original y no se activó SMOOTHHOLD.

~~~text
python -B smooth_host.py smooth.json
python -B smooth_metrics.py smooth.json
~~~

La medición fue exclusivamente de recepción pública. El proveedor
no registró eventos nuevos, sesión de datos ni tráfico de la SoftSIM.

La revisión de Sol D reprodujo las diferencias, los contadores y la
correspondencia del ejecutable con la imagen. **PASS de integridad y
FAIL de selección**. También comprobó las 5.615 comparaciones entre
aciertos y fallos dentro de sus estratos de la [retrospectiva](PILOT_FOLLOWUP.md).
La consulta de Monogoto la realizó la sesión principal por separado.
