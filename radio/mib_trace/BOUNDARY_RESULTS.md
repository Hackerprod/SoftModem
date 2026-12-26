# BOUNDARY · Medición de errores de signo en recepción pública

[Plan cerrado](BOUNDARY_PROTOCOL.md) · [Definiciones](TRUTH_PROTOCOL.md)

## 1. Aislamiento del fallo

Se comparó el contenido de la aplicación residente en la placa con
truth.bin antes de los dos reinicios. Los dos reprodujeron el rechazo
anterior con autoprueba correcta. El informe tenía count=0, err=1,
calls=0, cycles=0, peak=0 y self=1, sin paquetes TR1. Estos campos
identifican un problema de preparación del informe o de su memoria.
No identifican por sí mismos la condición que falló en TRUTH.

## 2. Control de la medición corregida

La imagen de esta fase fue boundary.bin con SHA-256
`65FCFD8594A7733B40F063DEE3EDE65E6D234AA7CCF4E147C926622F19A3B585`.
Se mantuvo la misma ruta de enlace descendente con SHA-256 de dl_rar.c
`8C8F0D9AC7817EC85826DEB58E866A309ABCE15A90733A007B81969C69D663CF`.
El nuevo estado del contador conserva la precisión y ocupa 292 de
296 bytes. La marca de apertura cabe en el relleno de ANCHOR. C
comprobó la suma de las dos palabras en 512 casos límite y 100.000
incrementos. El control local de las funciones anteriores volvió a
pasar los 250 casos de extracción de bits y preservación de la primera
observación antes y después de la suma.

En la placa, ambas aperturas y ambos cierres dieron máscara 15 con
ready=1. Hubo memoria, correspondencia con LATE, espacio y alineación
de cuatro bytes. El requisito de ocho habría rechazado la dirección
en esos dos barridos. Es evidencia directa de esa condición en la imagen
nueva. No se conservaron las mismas banderas en la serie histórica fallida.

Se recibieron 44/44 paquetes TR1, 384/384 Y1 y 192 inspecciones por cada
subtrama, con ocho sondeos y 190/190 intervalos positivos de dos pasos.
Las 78 referencias se repartieron en 39 por sesión. En las 57 directas
de ambos métodos hubo 2.000 signos discrepantes, frente a 7.067 en
el control de giro y 14.606 en la inversión. Quedaron 266 posiciones de
valor cero aparte. El objetivo de tiempo estricto fue 189/190. Un
intervalo excedió el límite de 40 ms en dos ciclos, 8,33 ns al reloj
nominal. El máximo observado fue 40,000008333 ms. La medida es interna.
No se interpreta como una calibración contra una fuente externa.

La validación de cabecera del PC recibió una comprobación redundante
de 22 paquetes antes del inicio del lector de la serie, después de su
primera batería de pruebas. El analizador y el número exigido de
paquetes permanecieron idénticos. El archivo cerrado se revalidó con el
lector definitivo y la batería de 20 pruebas. Los resultados de este
control no entran en la serie estadística.

## 3. Ocho reinicios independientes

Se verificó la misma imagen en la placa sin reescribirla. El registro
boundary.json tiene SHA-256
`4B68419684435B3B46558716DA6D6703098EA084C2F3AD947495D580F692B852`.
Se recibieron 176/176 paquetes TR1, 1.536/1.536 Y1, 768/768 inspecciones
en cada subtrama y los 32 sondeos. Las ocho reservas dieron 15 al
inicio y al final. Se midieron 760/760 intervalos positivos de dos pasos
dentro del límite, mínimo 39,999704167 ms, mediana 39,999850000 y máximo
39,999991667. No se han sustituido intentos.

Las 135 directas dieron 4.649 discrepancias sobre 39.318 signos no
nulos, 34.669 con inversión y 16.729 con giro. Hubo 642 ceros entre
39.960 posiciones. En total se generaron 255 referencias a partir de
352 primeras lecturas. Sus 3.499.227 ciclos de medición incluyen un
máximo de 15.602 ciclos por referencia. El tiempo de ejecución se
informa como control de la medición.

### Error en el primer intento

La última columna numérica se calcula por estrato y después por sesión.
La fase 0 va con RV0 y la 2 con RV2. La sesión es la unidad del contraste.
No se ha elegido el mejor reinicio.

#### B con estimación temporal

| Sesión | Fase | Directas | Rescatadas | Fiables sin referencia | Sin asignación | Error directo % | Error rescatado % | Δ en puntos | Controles |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 0 | 13 | 9 | 0 | 0 | 9,686 | 15,070 | 5,384 | OK |
| 2 | 2 | 12 | 9 | 1 | 0 | 14,674 | 19,376 | 4,702 | OK |
| 3 | 0 | 7 | 11 | 3 | 1 | 13,962 | 19,448 | 5,486 | OK |
| 4 | 2 | 20 | 2 | 0 | 0 | 11,501 | 18,100 | 6,599 | OK |
| 5 | 0 | 13 | 6 | 1 | 2 | 11,457 | 14,700 | 3,243 | OK |
| 6 | 2 | 3 | 6 | 10 | 3 | 14,104 | 18,781 | 4,677 | OK |
| 7 | 0 | 20 | 2 | 0 | 0 | 8,110 | 14,377 | 6,267 | OK |
| 8 | 2 | 9 | 3 | 3 | 7 | 15,396 | 21,494 | 6,099 | OK |

**Contraste de signo PASS, 8/8 positivas, +5,307 puntos porcentuales.**
Con el mismo peso por sesión, las medias respectivas fueron 12,3612 % y
17,6682 %. De 176 oportunidades, 97 directas, 48 recuperadas por suma, 18 con
asignación sin referencia y 13 sin asignación de confianza. La tasa
media por lectura fue 11,565 % en directas y 17,797 % en rescatadas.
Los denominadores globales fueron 3.272 discrepancias entre 28.319
posiciones no nulas y 2.480 entre 13.943. Se separaron respectivamente
393 y 265 ceros. Las tasas agrupadas y la diferencia media por reinicio
tienen pesos diferentes. En fase 0, 53 directas al 10,090 % y 28
rescatadas al 16,661 %. En fase 2, 44 al 13,340 % y 20 al 19,387 %.
La fase coincide aquí con la versión de redundancia y el reinicio.
Esta comparación no identifica el efecto causal de la fase.

#### A con estimación original

| Sesión | Fase | Directas | Rescatadas | Fiables sin referencia | Sin asignación | Error directo % | Error rescatado % | Δ en puntos | Controles |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 0 | 4 | 15 | 3 | 0 | 11,780 | 17,690 | 5,910 | OK |
| 2 | 2 | 1 | 10 | 11 | 0 | 16,084 | 21,145 | 5,062 | OK |
| 3 | 0 | 2 | 9 | 9 | 2 | 10,968 | 20,599 | 9,631 | OK |
| 4 | 2 | 11 | 9 | 0 | 2 | 12,560 | 18,878 | 6,318 | OK |
| 5 | 0 | 2 | 13 | 5 | 2 | 11,351 | 18,722 | 7,371 | OK |
| 6 | 2 | 1 | 1 | 15 | 5 | 15,972 | 20,345 | 4,373 | OK |
| 7 | 0 | 14 | 8 | 0 | 0 | 10,876 | 15,519 | 4,643 | OK |
| 8 | 2 | 3 | 7 | 7 | 5 | 20,622 | 22,401 | 1,779 | OK |

En A hubo 38 directas, 72 rescatadas, 50 fiables sin referencia y 16
sin asignación, también sobre 176. Diferencia media descriptiva de
+5,636 puntos, positiva en ocho. Las tasas medias por lectura fueron
12,529 % y 19,122 %, con 249 y 392 ceros respectivamente.

### Pilotos frente a dispersión tras ecualizar

En B se contrasta la primera lectura directa frente a todos los fallos
con asignación fiable, incluidas las 18 sin referencia. Se sigue el
contraste descriptivo de [BALANCE](BALANCE_PROTOCOL.md).
Cada casilla es mediana en aciertos / mediana en fallos. Los pilotos T
se interpretan como mejores si son mayores. Las dispersiones D se
interpretan como mejores si son menores. Se conservó la escala original
al comparar. Las cifras en la tabla se redondean al mostrarse.

| Sesión | Observaciones | T11 | D11 | T23 | D1 | T01 | D0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 13 / 9 | 0,5679 / 0,5794 | 0,3444 / 0,3943 | 0,6522 / 0,6775 | 0,3485 / 0,4207 | 0,5024 / 0,5017 | 0,3913 / 0,4403 |
| 2 | 12 / 10 | 0,4733 / 0,4856 | 0,3917 / 0,4189 | 0,6933 / 0,5036 | 0,3761 / 0,3930 | 0,4516 / 0,4136 | 0,4005 / 0,4167 |
| 3 | 7 / 14 | 0,5855 / 0,5010 | 0,3630 / 0,3826 | 0,6723 / 0,6137 | 0,3598 / 0,3957 | 0,5257 / 0,4649 | 0,3874 / 0,4053 |
| 4 | 20 / 2 | 0,6522 / 0,6266 | 0,3420 / 0,4394 | 0,6152 / 0,5434 | 0,3370 / 0,4607 | 0,6318 / 0,5961 | 0,3582 / 0,4430 |
| 5 | 13 / 7 | 0,5747 / 0,5530 | 0,3287 / 0,3776 | 0,7080 / 0,7012 | 0,3484 / 0,3999 | 0,4989 / 0,4243 | 0,3851 / 0,4164 |
| 6 | 3 / 16 | 0,6128 / 0,4415 | 0,3770 / 0,4107 | 0,6177 / 0,4557 | 0,3678 / 0,4103 | 0,4617 / 0,4028 | 0,3778 / 0,4214 |
| 7 | 20 / 2 | 0,6819 / 0,6937 | 0,3438 / 0,5390 | 0,6799 / 0,6277 | 0,3500 / 0,5240 | 0,5184 / 0,6730 | 0,3571 / 0,4160 |
| 8 | 9 / 6 | 0,4498 / 0,5226 | 0,3396 / 0,3743 | 0,5929 / 0,4770 | 0,3410 / 0,3735 | 0,5492 / 0,4471 | 0,3560 / 0,4046 |
| Medianas de sesión | | 0,5801 / 0,5378 | 0,3441 / 0,4025 | 0,6623 / 0,5786 | 0,3493 / 0,4051 | 0,5104 / 0,4560 | 0,3815 / 0,4165 |

En las ocho sesiones las tres medianas de dispersión favorecen a las
directas. T11 las favorece en cuatro, T23 en siete y T01 en siete. Con
la misma asignación, fase y reinicio, hubo 608 cruces de acierto contra
fallo en B. T11 los ordenó a favor del acierto en 321 y D11 en 474.
T23 lo hizo en 396 y D1 en 510. T01 en 401 y D0 en 469. La ventaja
de D fue positiva por sesión en 7, 6 y 6 reinicios respectivamente.
En A hubo 434 cruces con resultados 306 y 345, 279 y 359, 295 y 337,
con un empate conjunto en la última zona. Las parejas con alguna
aceptación estricta fueron 110/176 en A y 151/176 en B. Esto incluye
seis segundas aceptadas en B sin referencia útil de la primera.

### Cuando se conoce el signo

En los 505 cruces de directas y rescatadas en B, T11 y D11 coincidieron
en la lectura de menor error 195 veces, solo T11 en 71 y solo D11 en
176. Ninguno coincidió en 63. El balance de D11 frente a T11 dio +0,2075
con siete sesiones favorables. Los de D1 y D0 dieron +0,1285 y +0,1204.
Las comparaciones reutilizan observaciones y no son independientes.

También importa separar los casos del mismo desenlace. En B, entre
661 cruces de directas con tasas distintas, T23 acertó el orden un
51,49 % y D1 un 59,51 % promediando por sesión. En los 162 cruces entre
rescatadas, T23 alcanzó 74,63 % y D1 49,66 %. Las ocho sesiones aportaron
a ambos análisis. Es un diagnóstico exploratorio. Ningún indicador
domina en todas las situaciones.

La discrepancia compara signos sistemáticos tras cuantización y
recuperación de tasa con un mensaje que el propio receptor obtuvo
usando esa señal. No estima la BER independiente ni la EVM. Falta un
valor de referencia para las 97 lecturas restantes entre ambos métodos.
La medición justifica estudiar cómo intervienen los pilotos de cada
tono en la ecualización. Por sí sola no identifica el origen del ruido,
ni selecciona una versión para continuidad prolongada.

### Reproducción local

Desde la carpeta del ensayo, con Python y pyserial, ejecutar
`python -B boundary_metrics.py boundary.json`. Incluye la comprobación
de trclose.json y boundarycheck.json antes de la serie de ocho. Para el
desglose descriptivo adicional por desenlace, aplicar
`balance_metrics.diagnosis([scratch_pairs.strata(s) for s in sesiones])`
a las ocho sesiones verificadas. Los indicadores individuales proceden
de `span_metrics.match(s,i)[1]` en las posiciones 8, 10, …, 94 con
asignación fiable. Las coordenadas son T11, D11, T23, D1, T01 y D0 en
los índices 8, 4, 3, 1, 2 y 0 del resultado, a escala de 10.000.

### Dictamen D

Sol reconstruyó las tramas de las dos clases, sus controles, orientación
y emparejamiento con una lectura independiente. Confirmó los tres PASS
de la fase 3, integridad y orientación, contraste y tiempos. En el
contraste de aciertos contra fallos, al dar el mismo peso a cada sesión
T11 acertó el orden en el 53,32 % y D11 en el 79,73 %. S6 es la excepción
al predominio de D11. Los recuentos brutos de 608 cruces arriba dan un
peso mayor a las sesiones con más cruces.

La comprobación de la placa y la consulta de actividad corresponden al
coordinador. Monogoto mostró cero eventos durante la serie, sin sesión
de datos. La prueba fue de recepción pasiva de información pública.
El firmware de GPS, su salva y MicroCore permanecieron intactos.

## Análisis exploratorio de las parejas sin referencia

De las 18 primeras fiables de B sin referencia, a nueve les faltó la
asignación de la segunda. Las otras nueve tuvieron dos asignaciones
fiables y se combinaron sin éxito, tres en S3 y seis en S6. Esta tabla
distingue las dos lecturas de cada pareja y solo compara las que se
combinaron de verdad en esos dos reinicios. Muestra medianas de los
grupos recuperado y sin recuperar, en ese orden.

| Sesión | Lectura | Parejas | T23 | D1 | T11 | D11 |
|---|---|---:|---:|---:|---:|---:|
| 3 | Primera | 11 / 3 | 0,5565 / 0,7197 | 0,3743 / 0,4323 | 0,5663 / 0,4228 | 0,3791 / 0,4304 |
| 3 | Segunda | 11 / 3 | 0,5801 / 0,5345 | 0,3941 / 0,4614 | 0,5481 / 0,4844 | 0,3986 / 0,4572 |
| 6 | Primera | 6 / 6 | 0,4557 / 0,4917 | 0,40455 / 0,4320 | 0,52045 / 0,3530 | 0,38475 / 0,44345 |
| 6 | Segunda | 6 / 6 | 0,42245 / 0,41665 | 0,4021 / 0,4364 | 0,38075 / 0,4073 | 0,3990 / 0,42865 |

El grupo que siguió fallando mostró mayor dispersión D1 y D11 en las
dos lecturas de ambas sesiones. Los pilotos T23 en la primera lectura
fueron mejores en los grupos que acabaron fallando. Es una comprobación
posterior, condicionada por el resultado de la primera y con muy pocos
casos. No altera las condiciones del ensayo.

Para reproducirla, por cada primera posición i de B con `join[i].trust`
y sin aceptación, exigir `join[i+1].trust` y `join[i+1].used`. Separar
por `join[i+1].accepted` y tomar medianas de las mediciones de cada
posición. El indicador de suma solo se pone al usar la primera lectura.
