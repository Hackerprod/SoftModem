# BUOY · Contraste retrospectivo de sesiones TIDE

[Datos de TIDE](TIDE_RESULTS.md) · [Análisis previsto de la serie nueva](BUOY_PROTOCOL.md)

Antes de abrir BUOY se aplicó a TIDE el contraste por sesiones
definido para FOCAL. Se usaron exclusivamente siete sesiones admitidas
de las ocho principales. Los controles no intervienen. Una sesión no
es enteramente acertada o fallida. Se compara el número de aceptaciones
en 80 posiciones y se separan los empates. Una asignación en una ruta
aporta su propia geometría y versión de redundancia, exista o no
asignación en la otra. No se inventa calidad sin poder ecualizar.
Las observaciones dentro de una sesión se correlacionan entre sí y
varios pares comparten sesión.

## Todas las parejas de sesiones en el mismo modo

De los 12 pares previstos por ruta, nueve son observables en TIDE.
Hay tres pares del modo 2 y seis del modo 3. Excluir el veto B1 deja
fuera tres pares de modo 2. Las columnas de calidad cuentan victorias
de la sesión con más aciertos frente a la de menos aciertos.

| Ruta | Ajuste | Empates | Pares con distinto éxito | Estratos comunes | Mayor T11 | Menor L | Ambas |
|---|---|---:|---:|---:|---:|---:|---:|
| A | Base | 4 | 5 | 40 | 2 | 4 | 2 |
| A | Con cuarto | 4 | 5 | 160 | 2 | 3 | 2 |
| B | Base | 3 | 6 | 48 | 3 | 4 | 1 |
| B | Con cuarto | 3 | 6 | 190 | 4 | 2 | 1 |

Base agrupa por geometría, fase, RV, orden y paridad. El segundo
cálculo añade el cuarto del tramo de 96 posiciones. Se restan medianas
de cada estrato y se promedian con el mismo peso dentro de cada par.
Los nueve pares observables aportan coincidencias de estrato cuando
tienen distinto número de aceptaciones. En B con ajuste de cuarto se
cubren 190 de 192 cruces previstos entre los seis pares sin empate.

La evidencia de ambos indicadores en la misma dirección se concentra
en las lecturas de una misma ocasión recuperadas al modificar el inicio
(21/21 con doble asignación, 20 de B3). La comparación entre sesiones
no da una separación consistente. Las ausencias primarias no permiten
medir la dispersión del bloque que habría correspondido a la asignación.
No se deriva un umbral de aceptación de estas comparaciones.

## Reproducción

El siguiente análisis usa los paquetes previos. No consume entradas
F1 ni inventa sus valores. Se corroboró con otra lectura de los dos
envíos de C1 e Y1 desde bytes y fracciones exactas.

~~~python
from pathlib import Path
import io,contextlib
import tide_scope as gate
import focal_metrics as fm
import coast_quality as cq
sessions=[]
with gate.scope():
 blocks,ad=gate.evaluate(Path(gate.SERIES[-1]))
 for name,(dat,flag) in zip(gate.SERIES,blocks):
  for i,r in enumerate(dat['sessions']):
   sessions.append(cq.analyze(gate.original(name),i,r,flag.get(i))._replace(name=f'{Path(name).stem}/S{i+1}'))
for a in 'ab':
 for q in (False,True):
  out=io.StringIO()
  with contextlib.redirect_stdout(out):
   fm.session_contrasts(sessions,a,q)
  print(out.getvalue().splitlines()[-1])
~~~
