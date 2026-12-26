# CONFIRM · Verificación prospectiva del método temporal

[Plan previo](CONFIRM_PROTOCOL.md) · [Comparación de sesiones anteriores](PILOT_SESSIONS.md)

Astra propuso una serie independiente para verificar el efecto de las
actualizaciones de canal en s4 y s8 con el combinador por promedio.
Sol revisó el plan. Luna preparó una imagen con la misma recepción
que BOUNDARY, un lector con controles separados y el diagnóstico de
calidad. El coordinador ejecutó las pruebas de placa. El resultado de
este ensayo se mantiene separado de TONE y los estudios exploratorios.

## Preparación

Verificación independiente de la diferencia de fuentes respecto a
BOUNDARY. En la línea 2106 del informe final de app_main.c la pausa
de un tick se aplica después de cada Y1. La fuente de recepción se
mantuvo idéntica y no se modificó ningún parámetro de radio, pilotaje
o decodificación. La imagen y la referencia tienen 510.608 bytes cada
una. Se comprobó la huella del ELF en la imagen y se verificó la
partición de aplicación después de la carga.

| Elemento | SHA-256 |
|---|---|
| Protocolo | `172211B4C3F8A1A8373D366E47672F8103FCA8691C0A9E33856AAAA0535D9AC4` |
| app_main.c | `5C19F9302253DDE52E49E2125BB443E47B5BCAF5BA8B5013B2067602B8CAD2BF` |
| dl_rar.c | `8C8F0D9AC7817EC85826DEB58E866A309ABCE15A90733A007B81969C69D663CF` |
| confirm.bin | `CF76C07F1C63B45DDD6396A29C720A2283CA7C2E9BEE7B925F42B5584DCF94CD` |
| confirm.elf | `7B5A48D6C038B23F1A8F982B3502501D1C9970B2A2534C0959F2B1EDC64D3E3C` |

Se verificaron en PC las diez pruebas del lector nuevo, las 27 de
lectores anteriores y los 250 casos de disposición de los signos. El
programa aplicado a las ocho sesiones históricas de BOUNDARY reproduce
los 639 casos, la ventaja de 41 parejas y el contraste de signos
anterior. Esa reproducción no forma parte de la serie de placa nueva.

## Control previo

Dos reinicios de control, orden 23 e inversión 00. Las dos rondas
llegaron íntegras. Se verificaron 44 TR1, 384 Y1, 192 inspecciones
por subtrama, ocho sondeos y 190 intervalos positivos de dos pasos
entre 39,999712500 y 39,999987500 ms. Las 67 directas con una palabra
validada dieron 2.178 discrepancias, frente a 17.289 en las invertidas
y 8.243 en el control rotado, con 365 ceros aparte. Se aceptaron las
44 parejas en ambos métodos. A registró 28 directas frente a 39 de B.
Estas cifras de control se excluyen de la selección. La huella de
confirmcheck.json es
`64E32471701FD9D10C41F374BF7259F1463F496F854F3B91D43D79D69EAF17F9`.

## Serie independiente en la placa

**Selección PASS.** Ocho reinicios, 768 inspecciones en SF5 y 768 en
SF6. Todos los vetos y las máscaras de control se verificaron. El
registro conservó 176 paquetes TR1 y 1.536 Y1, sin exclusiones ni
sustituciones. Se confirmaron 32 sondeos independientes. Los 760
intervalos fueron positivos de dos pasos, entre 39,999704167 y
39,999970833 ms con mediana 39,999850000. Esto es tiempo interno del
receptor. En las 161 primeras aceptadas con referencia hubo 5.707
discrepancias frente a 41.210 en el control invertido y 19.952 en el
rotado. Se contaron aparte 739 ceros entre 47.656 posiciones. La
huella SHA-256 de confirm.json es
`42B2638FFFE1735A0413045DCD93E0A890E5B174C4932D23B5BB08612ECFAEB9`.

### Calidad sobre los mismos símbolos y decisiones intercaladas

Las seis columnas de calidad son medianas de la diferencia por
asignación, B menos A en unidades de 0,0001. Un ΔD negativo corresponde
a menor dispersión y un ΔT positivo a mayor coherencia de los pilotos
reservados. Cada método dispone de 22 parejas por sesión. La última
fila usa las 649 asignaciones fiables tras calibrar, incluidas las que
fallaron. La comparación emparejada de calidad usa la misma señal en
ambas ramas. La aceptación estricta de SIB1 usa una única decisión en
la ruta preasignada.

| Sesión | Fiables | ΔD0 | ΔD1 | ΔD11 | ΔT01 | ΔT23 | ΔT11 | Directas A / B | Parejas válidas A / B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 86 | -201 | -527,5 | -643,5 | 1497,5 | 610,5 | 754,5 | 13 / 16 | 20 / 22 |
| 2 | 68 | -232 | -437 | -401,5 | 1541 | 735,5 | 190 | 0 / 6 | 4 / 16 |
| 3 | 84 | -237 | -410 | -517,5 | 1222 | 712,5 | 538 | 5 / 13 | 15 / 16 |
| 4 | 85 | -310 | -440 | -451 | 807 | 494 | 635 | 1 / 11 | 9 / 18 |
| 5 | 81 | -166 | -396 | -441 | 1089 | 932 | 287 | 7 / 18 | 19 / 20 |
| 6 | 84 | -300 | -505 | -416 | 1346,5 | 659,5 | 688,5 | 4 / 19 | 16 / 22 |
| 7 | 84 | -296 | -634,5 | -622 | 1219,5 | 595,5 | 569 | 7 / 17 | 16 / 22 |
| 8 | 77 | -163 | -273 | -301 | 1188 | 442 | 520 | 7 / 17 | 17 / 20 |
| Total | 649 | -242 | -443 | -452 | 1213 | 619 | 556 | 44 / 117 | 116 / 156 |

Las seis medianas fueron favorables simultáneamente en ocho de ocho
sesiones. Por asignación D0 disminuyó en 476, D1 en 535 y D11 en 526
de 649. T01 aumentó en 598, T23 en 496 y T11 en 509 de 649. No todos
los símbolos mejoran. Las medianas agrupadas de las diferencias de
T11 y D11 fueron +0,0556 y −0,0452.

| Desenlace | Original A | Temporal B |
|---|---:|---:|
| Parejas previstas | 176 | 176 |
| Primera aceptada directamente | 44 | 117 |
| Rescatada con suma de las dos lecturas | 70 | 34 |
| Segunda sola aceptada tras perder la primera | 2 | 5 |
| Al menos una lectura válida | 116 | 156 |
| Sin aceptación en la pareja | 60 | 20 |
| Oportunidades individuales con asignación fiable de 352 | 323 | 326 |
| Oportunidades con asignación fiable y fallo de CRC | 191 | 78 |

El temporal ganó en las ocho sesiones por entre 1 y 12 parejas. La tasa
de lectura de pareja pasó de 65,91 % a 88,64 %, una diferencia de 40
parejas y 22,73 puntos porcentuales. La primera lectura pasó de 25,00 %
a 66,48 %. Los dos métodos difirieron en solo tres asignaciones fiables
totales, frente a 113 fallos de CRC menos con la estimación temporal.
Cada intento tiene un único resultado. No se sabe qué habría decidido
el otro método sobre la misma captura.

### Pilotos y dispersión entre aciertos y fallos fiables de B

Medianas en el orden aciertos / fallos. Se incluyen las primeras fiables
sin referencia incluso si también falla la segunda. No se sustituyen
ausencias por ceros.

| Sesión | Casos | T11 | D11 | T23 | D1 | T01 | D0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 16 / 6 | 0,6067 / 0,6436 | 0,3018 / 0,4096 | 0,7453 / 0,7909 | 0,3105 / 0,4249 | 0,6038 / 0,6182 | 0,3508 / 0,4417 |
| 2 | 6 / 10 | 0,4196 / 0,3963 | 0,3582 / 0,4548 | 0,4928 / 0,5431 | 0,3528 / 0,4487 | 0,4305 / 0,3106 | 0,3760 / 0,4439 |
| 3 | 13 / 8 | 0,6095 / 0,4778 | 0,3653 / 0,4739 | 0,6665 / 0,5781 | 0,3660 / 0,4636 | 0,5006 / 0,4088 | 0,3888 / 0,4154 |
| 4 | 11 / 11 | 0,5888 / 0,4672 | 0,3427 / 0,3811 | 0,5850 / 0,5922 | 0,3568 / 0,3789 | 0,4723 / 0,3823 | 0,3985 / 0,4375 |
| 5 | 18 / 2 | 0,5577 / 0,4967 | 0,3634 / 0,3806 | 0,6765 / 0,6403 | 0,3680 / 0,3810 | 0,4825 / 0,4070 | 0,3940 / 0,4231 |
| 6 | 19 / 3 | 0,5563 / 0,5381 | 0,3284 / 0,3525 | 0,7144 / 0,6998 | 0,3417 / 0,3597 | 0,5202 / 0,6007 | 0,3791 / 0,4003 |
| 7 | 17 / 4 | 0,5918 / 0,4214 | 0,3475 / 0,4222 | 0,6484 / 0,5629 | 0,3466 / 0,4042 | 0,5435 / 0,4254 | 0,3856 / 0,4436 |
| 8 | 17 / 2 | 0,5864 / 0,4880 | 0,3775 / 0,4490 | 0,7155 / 0,7461 | 0,3836 / 0,4431 | 0,4683 / 0,5021 | 0,3848 / 0,4583 |

Las medianas de las tres dispersiones fueron mayores en los fallos en
8/8 sesiones. Los pilotos T11, T23 y T01 fueron menos coherentes en
7/8, 4/8 y 5/8 respectivamente. Con el método crudo A hubo siete
sesiones comparables, con medianas de D11, D1 y D0 mayores en los
fallos en seis, siete y siete respectivamente.

En 576 cruces comparables de B por reinicio, fase y asignación, hubo
183 casos donde el piloto final T11 favoreció a la primera fallida pero
la dispersión final D11 favoreció a la aceptada. En solo 60 de esos 183
aumentó la proporción de ceros en el cuantizador y en 104 el giro
absoluto de los pilotos. En los 233 cruces análogos de T23 y D1,
aumentaron los ceros en 104 y el giro en 127. En los 576 cruces, dando
el mismo peso a cada estrato y después a cada sesión, los fallos tuvieron
0,107 puntos porcentuales más de ceros y 0,059 radianes más de giro medio.
La frecuencia de ceros no basta para explicar las diferencias observadas.
La asociación con el giro tampoco prueba una causa física.

### Signos y cobertura de las parejas

La tasa e de la primera lectura procede de la comparación en placa con
la palabra validada, después de cuantizar y recuperar la tasa. Se excluyen
los ceros y se separan las primeras sin referencia. En la tabla de B,
la columna Δ expresa puntos porcentuales. Cada tasa se calcula primero
por observación. No se restan tasas agrupadas por bits para obtener el
contraste ponderado.

| Sesión | Fase | Directas | Rescatadas | Fiables sin referencia | Sin asignación | Error directo % | Error rescatado % | Δ en puntos | Controles |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 0 | 16 | 6 | 0 | 0 | 7,225 | 13,817 | 6,592 | OK |
| 2 | 2 | 6 | 7 | 3 | 6 | 15,451 | 19,985 | 4,534 | OK |
| 3 | 0 | 13 | 3 | 5 | 1 | 10,675 | 17,115 | 6,441 | OK |
| 4 | 2 | 11 | 7 | 4 | 0 | 15,266 | 21,737 | 6,471 | OK |
| 5 | 0 | 18 | 2 | 0 | 2 | 11,172 | 18,367 | 7,195 | OK |
| 6 | 2 | 19 | 3 | 0 | 0 | 14,195 | 15,307 | 1,111 | OK |
| 7 | 0 | 17 | 4 | 0 | 1 | 9,800 | 16,078 | 6,278 | OK |
| 8 | 2 | 17 | 2 | 0 | 3 | 12,672 | 14,751 | 2,079 | OK |

En B el contraste de signos fue positivo en los ocho reinicios,
+5,088 puntos porcentuales de media dando el mismo peso a cada reinicio.
B tuvo 3.983 discrepancias y 528 ceros en 34.632 posiciones directas y
1.754 discrepancias y 163 ceros en 10.064 posiciones rescatadas.
En A siete sesiones admitieron el contraste y las siete diferencias
fueron positivas, +4,547 puntos en esas siete. S2 no tuvo directas en
A. Las tasas dependen de la propia decodificación. No hay referencia
independiente para las parejas que nunca se resolvieron.

| Parejas que no produjeron aceptación | Original A | Temporal B |
|---|---:|---:|
| Suma de dos lecturas fiables que falló | 37 | 9 |
| Únicamente la primera tuvo asignación | 9 | 3 |
| Únicamente la segunda tuvo asignación | 13 | 4 |
| Ninguna tuvo asignación | 1 | 4 |
| Total | 60 | 20 |

En las tres sesiones donde hubo tanto sumas fallidas como recuperadas
de B, el contraste generó 51 cruces. En 18 de ellos la segunda lectura
de la pareja que siguió fallando tuvo mejor T11 pero mayor D11. No se
atribuye la pérdida solo a los pilotos. Los 12 casos de B con primera
fiable sin referencia incluyen las nueve sumas fallidas y las tres
parejas sin asignación en la segunda.

## Comparación entre reinicios

Aplicando por separado el criterio del [análisis de sesiones](PILOT_SESSIONS.md)
se recuperaron todas las parejas de B en S1, S6 y S7. En los otros
cinco reinicios se perdió al menos una. Se compararon las medianas de
las 65 y 98 primeras fiables, respectivamente, dando a cada sesión
el mismo peso en su grupo. Las sesiones sin pérdidas presentaron mejor
dispersión en las tres zonas en los siete cruces de la misma fase.
Los cruces no son independientes.

| Indicador | Sin pérdidas, 3 sesiones | Con pérdidas, 5 sesiones | Cruces favorables de 7 |
|---|---:|---:|---:|
| T01 | 0,5264 | 0,4683 | 5 |
| T23 | 0,70845 | 0,6409 | 4 |
| T11 | 0,5678 | 0,55195 | 5 |
| D0 | 0,38185 | 0,40635 | 7 |
| D1 | 0,34705 | 0,3719 | 7 |
| D11 | 0,3451 | 0,3739 | 7 |

## Dictamen de selección

Sol D verificó la generación, la integridad de los dos controles y las
ocho sesiones, la cobertura, los signos, el tiempo, el emparejamiento
y las tablas. **PASS en los cinco criterios.** Se habilita la prueba de
continuidad en un conjunto nuevo, con aplicación propia. La recepción
intercalada no acredita por sí sola la continuidad. Se analizó difusión
pública de forma pasiva. No hubo eventos de Monogoto ni sesión de datos
en las ventanas de las dos series. La salva y MicroCore se conservan.

## Reproducción en PC sin dispositivo

~~~powershell
python -B confirm_metrics.py --self-test
python -B confirm_metrics.py confirmcheck.json
python -B confirm_metrics.py confirm.json
python -B confirm_diagnostics.py confirm.json
~~~

La última orden muestra los contrastes descriptivos con denominadores
de cruces comparables y separa los casos sin asignación. Los casos de
la prueba local del lector no intervienen en las cifras de radio.
