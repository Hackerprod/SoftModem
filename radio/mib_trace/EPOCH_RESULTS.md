# Cuánto aporta renovar el canal en los tres últimos símbolos

[Plan previo](EPOCH_PROTOCOL.md) · [Cálculo](epoch_metrics.py) · Registro (`epoch.json`, archivo local) · Imagen (`epoch.bin`, archivo local)

**Ocho reinicios en el ESP32-S3, recepción física de información pública.**
Cada intento mide A y B en las mismas muestras. Solo el asignado interviene
en la lectura y, cuando procede, en la combinación de la pareja.
A conserva el canal inicial. B suaviza los pilotos y renueva los puertos
0 y 1 en el símbolo 4, los puertos 2 y 3 en el 8 y nuevamente 0 y 1 en el
11. P conserva el estado de B anterior al último ajuste y solo participa
como referencia para medir el efecto de ese ajuste.

## Resultados por sesión

Las cuatro primeras diferencias son de B menos A. Las dos últimas
comparan B con P. Se indica la mediana de las diferencias sobre las
mismas muestras. Menor D indica menos dispersión de las componentes
después de ecualizar. Mayor T indica mejor coherencia con pilotos que
no se usaron para entrenar ese ajuste. En las tres columnas de recuentos
se muestra A seguida de B.

| Sesión | Asignaciones | ΔD0 | ΔD1 | ΔT01 | ΔT23 | ΔT11 | ΔD11 | Primeras /22 | Parejas /22 | Válidas /44 | Saltos |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 83 | −0,0234 | −0,0319 | +0,1358 | +0,1002 | −0,0038 | +0,0031 | 4 y 19 | 18 y 22 | 19 y 33 | 0 |
| 2 | 83 | −0,0239 | −0,0369 | +0,1026 | +0,0067 | −0,0234 | −0,0108 | 4 y 8 | 16 y 21 | 17 y 27 | 1 |
| 3 | 85 | −0,0253 | −0,0324 | +0,161 | +0,073 | −0,0156 | −0,0029 | 1 y 13 | 15 y 20 | 15 y 30 | 2 |
| 4 | 85 | −0,0324 | −0,0569 | +0,0873 | +0,0228 | −0,0246 | −0,0027 | 6 y 18 | 20 y 22 | 22 y 39 | 0 |
| 5 | 88 | −0,03215 | −0,0415 | +0,13395 | +0,07425 | +0,02595 | −0,0098 | 4 y 15 | 19 y 21 | 22 y 34 | 1 |
| 6 | 85 | −0,0294 | −0,0415 | +0,0912 | +0,069 | −0,0252 | −0,0047 | 4 y 11 | 15 y 20 | 15 y 28 | 2 |
| 7 | 82 | −0,0209 | −0,0204 | +0,16415 | +0,0875 | +0,01405 | −0,00895 | 1 y 9 | 10 y 20 | 10 y 24 | 4 |
| 8 | 85 | −0,0262 | −0,0325 | +0,0988 | −0,0168 | −0,0288 | +0,0003 | 4 y 15 | 18 y 21 | 19 y 34 | 2 |
| Total o mediana | 676 | −0,02615 | −0,03715 | +0,1171 | +0,05305 | −0,0156 | −0,004 | 28 y 108 | 131 y 167 | 139 y 249 | 12 |

Se inspeccionaron 768 posiciones y sus 768 controles. En calibración
hubo 60 asignaciones y cinco mensajes válidos en 64 oportunidades. De las
704 restantes, 676 permitieron medir. Las 28 sin asignación se mantienen
en todos los denominadores de lectura. La ruta A combinó 135 veces y
tuvo 103 aciertos con combinación. La ruta B combinó 55 veces y acertó
52 de ellas. La combinación depende de la primera lectura.

En todas las asignaciones medibles la cola empezó en la componente
1.248 y cubrió las últimas 384 de 1.632. Se usaron 6.760 referencias
reservadas en s8 y otras 6.760 en s11. Renovar en s11 mejoró T11 y
D11 al mismo tiempo en 184 asignaciones. En 195 redujo la dispersión y
empeoró la predicción de pilotos. En 118 mejoró T11 y aumentó la
dispersión. Empeoraron ambas medidas en 179. La mediana D11 frente a
la ruta inicial A mejoró 0,0441. Frente a P la mejora mediana fue
0,004 y la coherencia con los pilotos reservados cayó 0,0156.
No se suman las medianas y no se puede atribuir a s11 la diferencia de
lecturas completas, ya que P nunca decidió una lectura.

## Primeras lecturas tras calibrar

| Ruta | Resultado | Casos | D0 | D1 | T01 | T23 | D11 |
|---|---|---:|---:|---:|---:|---:|---:|
| A | Válida | 28 | 0,3990 | 0,38835 | 0,43155 | 0,6262 | 0,37965 |
| A | Fallida | 140 | 0,4235 | 0,4263 | 0,3151 | 0,5342 | 0,42995 |
| B | Válida | 108 | 0,3759 | 0,35705 | 0,45525 | 0,61595 | 0,35825 |
| B | Fallida | 58 | 0,41425 | 0,4002 | 0,3899 | 0,5597 | 0,3927 |

Además hubo 8 y 10 primeras oportunidades sin asignación, respectivamente.
En la ruta B, para el mismo reinicio, asignación, fase, RV, K y CFI, el
acierto tuvo menor D1 en 545 de 683 comparaciones, menor D11 en 512 y
mayor T23 en 397. Los empates valen medio punto. Las comparaciones usan
lecturas compartidas. El ejecutable de análisis da los recuentos de los
16 grupos por modo, brazo y paridades, incluidos los casos sin asignación.

## Decisión

Las 1.536 copias X1 se recibieron íntegras. Los controles SF6, PROBE
y de validación del mensaje fueron limpios. B ganó en primeras lecturas
y parejas en los ocho reinicios. Siete mejoraron las cuatro primeras
medidas. Solo dos mejoraron las seis y la mediana conjunta de T11 fue
negativa. Hubo 748 de 760 intervalos positivos de dos pasos. De los 12 de
seis pasos, 11 siguieron a un intento con asignación y sin CRC válido.
Cinco de estos saltos impidieron combinar tras un fallo de primera
lectura. La cronología no permite atribuirles una causa individual.

**FAIL para seleccionar EPOCH.** No se ejecutó HOLD. Se conserva tanto
la mejora de la lectura de la difusión pública como la falta de evidencia
a favor de la actualización en s11. La consulta al proveedor durante el
ensayo no encontró eventos, sesión de datos ni consumo. No se utilizó
la SoftSIM para recibir.

~~~text
python -B epoch_host.py epoch.json
python -B epoch_metrics.py epoch.json
~~~

El primer programa verifica la recogida y el segundo también exige la
selección del candidato, con salida 2 al no cumplirse las condiciones.


### Integridad de los archivos y procedencia

Sol D reprodujo el código fuente en memoria y reconstruyó las dos
rondas X1, el cronograma y las decisiones. El máximo alternativo
fue 0,231264 frente al límite de 0,25. No hubo veto de SF6. El recuento
independiente confirmó la mejora de parejas, el incumplimiento de
calidad y los 12 intervalos de seis pasos.

- El procesamiento parte de los generadores [LATE](make_late.py) y
  [REUSE](make_reuse.py). La renovación de s11 se implementa en
  [epoch_phy.py](epoch_phy.py), sin trasladar funciones nuevas de
  terceros. Se mantiene la licencia AGPL-3.0-or-later de la base.
- La medición en placa usa [make_epoch.py](make_epoch.py) y
  [epoch_wire.inc](epoch_wire.inc). El receptor de la PC usa
  [epoch_host.py](epoch_host.py) y [epoch_wire.py](epoch_wire.py).
  Los validadores de formato también se comprobaron en memoria.
  Todas las cifras de radio del informe proceden del registro físico.
- SHA-256 del protocolo previo
  `E569A8E6CF0A1A0EB8EEA2A8C43C41BD6DB968B49FA06705F614EE065509FFA4`.
- SHA-256 de la imagen
  `303106E3848246A886F9E7FFBFFF1244F03F87C4C86064620AD4E39E2944FDBC`.


La revisión D confirmó las siete secciones cargadas del ELF frente al
binario. De los cinco saltos dentro de una pareja, cuatro correspondían
a A y uno a B. Los 12 saltos se obtienen de los pasos observados.
El contador agregado de margen temporal no sirve para deducirlos.
Los registros agregados permiten contrastar las decisiones y los
recuentos. Sin las muestras no se puede volver a calcular cada medida
física de coherencia.

Al separar las dos paridades de entrenamiento de s11, en 337 y 339
asignaciones aparecieron medianas de T11 de −0,0093 y −0,0217, con
cambios D11 de −0,0046 y −0,0031. La caída de coherencia agregada se
observó con ambas selecciones alternas de pilotos.


### Primera lectura por fase de captura

| Fase inicial | A con asignación /88 | B con asignación /88 | A válida /88 | B válida /88 |
|---|---:|---:|---:|---:|
| 0 | 83 | 83 | 10 | 56 |
| 2 | 85 | 83 | 18 | 52 |

La ruta temporal obtuvo más primeras lecturas con ambas fases. Las
fases se asignaron por reinicio, de modo que esta tabla no aísla la fase
de las condiciones de señal de cada sesión.
