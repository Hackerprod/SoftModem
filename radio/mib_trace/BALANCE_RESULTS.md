# BALANCE · Contraste de pilotos y dispersión sin sobreponderar sesiones

## Resultado de la serie en placa

**Integridad FAIL, 7 de 8**. Se respetó el [plan previo](BALANCE_PROTOCOL.md)
y el binario existente. Se comprobó su huella en la placa y se ejecutaron
ocho reinicios sin volver a escribirlo. La medición no modifica la decisión
de [SCRATCH](SCRATCH_RESULTS.md) ni habilita su serie de continuidad.

Las siete sesiones verificadas cubrieron 672 posiciones por subtrama, 28
sondeos, 1.344 copias Y1 íntegras y 665 intervalos de dos pasos.
El tiempo mínimo fue 39,999725 ms, la mediana 39,999858 ms y el máximo
40,000000 ms. De 56 observaciones iniciales, 52 tuvieron asignación de
confianza y 11 resultaron válidas. En las 154 parejas de cada método
hubo 77 parejas válidas con A y 136 con B.

En el octavo reinicio de la serie, Y1 registró una línea dañada y faltaron
los índices 50 y 51 de la primera ronda. Se recibieron 190 paquetes de
192, los 96 índices estaban en la segunda ronda y el recuento total fue
1.534/1.536. El observador adicional de contadores registró cero fallos
en los ocho intentos. No observa las líneas Y1, que tienen verificación
propia. No se identifica la causa del daño. S8 queda fuera de los
contrastes. En el diagnóstico separado, fue precisamente una sesión
favorable con 11 primeras lecturas de 22 en A y 22 de 22 en B. Los
dos métodos cubrieron las 22 parejas. B tampoco tiene desenlaces
mixtos en esa sesión. No se sustituye ninguna sesión.

## Resultados por sesión

Cada balance positivo indica ventaja descriptiva de la dispersión
frente a la coherencia de pilotos en la zona indicada. Cada sesión pesa
uno y dentro de ella cada estrato mixto pesa uno. Las categorías de la
tabla son las del contraste principal D11 frente a T11. La unidad de
la diferencia está en la escala de −1 a +1. La media de ocho queda N/D
en los tres contrastes de cada método. Las comparaciones internas son
dependientes y no permiten inferir causalidad.

### Estimación original A

| Sesión | Aciertos / fallos / ausencias | Estratos | Cruces | Ambos / D / T / ninguno / empate | D11 y T11 | D1 y T23 | D0 y T01 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0/21/1 | 0 | 0 | 0/0/0/0/0 | N/D | N/D | N/D |
| 2 | 0/22/0 | 0 | 0 | 0/0/0/0/0 | N/D | N/D | N/D |
| 3 | 0/18/4 | 0 | 0 | 0/0/0/0/0 | N/D | N/D | N/D |
| 4 | 1/20/1 | 1 | 20 | 14/6/0/0/0 | +0,3000 | +0,5000 | -0,1000 |
| 5 | 4/17/1 | 1 | 68 | 33/22/7/6/0 | +0,2206 | -0,0147 | +0,5294 |
| 6 | 5/16/1 | 1 | 80 | 46/29/1/4/0 | +0,3500 | +0,5250 | +0,2000 |
| 7 | 2/20/0 | 1 | 40 | 27/7/4/2/0 | +0,0750 | +0,2750 | +0,0750 |
| 8 | Incompleta |

En cuatro sesiones de ocho fue posible hacer el contraste. En las
tres primeras no se obtuvo ningún acierto inicial. Se observaron 12
aciertos, 134 fallos y ocho oportunidades sin asignación, más 22 sin
validación completa. En 208 cruces se favoreció solo a D11 en 64 y
solo a T11 en 12. La diferencia media de las sesiones disponibles fue
+0,2364, favorable en cuatro de cuatro.

### Estimación temporal B

| Sesión | Aciertos / fallos / ausencias | Estratos | Cruces | Ambos / D / T / ninguno / empate | D11 y T11 | D1 y T23 | D0 y T01 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 9/12/1 | 1 | 108 | 54/33/18/2/1 | +0,1389 | +0,2778 | +0,0093 |
| 2 | 14/7/1 | 1 | 98 | 43/27/8/20/0 | +0,1939 | +0,2245 | -0,1531 |
| 3 | 5/12/5 | 1 | 60 | 24/29/2/5/0 | +0,4500 | +0,2167 | +0,2667 |
| 4 | 6/13/3 | 1 | 78 | 45/9/19/5/0 | -0,1282 | +0,3077 | +0,2179 |
| 5 | 18/3/1 | 1 | 54 | 31/7/8/8/0 | -0,0185 | +0,2037 | -0,2037 |
| 6 | 17/5/0 | 1 | 85 | 32/35/6/12/0 | +0,3412 | +0,1765 | +0,0824 |
| 7 | 10/10/2 | 1 | 100 | 46/31/18/4/1 | +0,1300 | +0,3100 | +0,2000 |
| 8 | Incompleta |

En siete sesiones hubo 79 aciertos, 62 fallos y 13 oportunidades sin
asignación, más 22 sin validación completa. De los 583 cruces, 275
favorecieron al acierto en ambas medidas, 171 solo en D11, 79 solo
en T11, 56 en ninguna y dos empataron. El balance principal de las
sesiones disponibles fue +0,1582, favorable en cinco de siete.
El secundario D1 frente a T23 fue +0,2453, favorable en las siete.
D0 frente a T01 dio +0,0599 en promedio y cinco de siete favorables.

### Medianas de primeras lecturas en B

Cada celda presenta aciertos y luego fallos, sin combinar observaciones.
La dispersión se calcula por magnitud de las componentes tras ecualizar.
La mediana agrupada de lecturas de la última fila es descriptiva y
distinta del balance por reinicio.

| Sesión | Acierto / fallo / sin asignación | T01 | D0 | T23 | D1 | T11 | D11 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 9 / 12 / 1 | 0,4789 y 0,3761 | 0,3885 y 0,4082 | 0,674 y 0,6418 | 0,3762 y 0,4076 | 0,4951 y 0,3856 | 0,3828 y 0,4162 |
| 2 | 14 / 7 / 1 | 0,4674 y 0,4147 | 0,3883 y 0,3858 | 0,5615 y 0,5628 | 0,3735 y 0,3945 | 0,4919 y 0,5114 | 0,381 y 0,4049 |
| 3 | 5 / 12 / 5 | 0,4452 y 0,3572 | 0,366 y 0,4204 | 0,653 y 0,5717 | 0,3703 y 0,3963 | 0,3835 y 0,3821 | 0,3627 y 0,4074 |
| 4 | 6 / 13 / 3 | 0,4891 y 0,4557 | 0,3779 y 0,4252 | 0,5753 y 0,6566 | 0,3794 y 0,4251 | 0,5503 y 0,4583 | 0,3821 y 0,4065 |
| 5 | 18 / 3 / 1 | 0,4245 y 0,3251 | 0,3512 y 0,3443 | 0,7445 y 0,681 | 0,3457 y 0,3841 | 0,5607 y 0,4724 | 0,3489 y 0,383 |
| 6 | 17 / 5 / 0 | 0,512 y 0,4475 | 0,3694 y 0,3962 | 0,5948 y 0,5733 | 0,3608 y 0,4032 | 0,4992 y 0,4978 | 0,3601 y 0,3948 |
| 7 | 10 / 10 / 2 | 0,424 y 0,4379 | 0,3912 y 0,4292 | 0,6333 y 0,6242 | 0,3581 y 0,4068 | 0,5148 y 0,456 | 0,3515 y 0,4038 |
| Total | 79 / 62 / 13 | 0,4572 y 0,4012 | 0,3721 y 0,4106 | 0,6487 y 0,6222 | 0,3646 y 0,4012 | 0,4992 y 0,4526 | 0,3625 y 0,4054 |

La segunda oportunidad combinada logró validar 51 de los 62 fallos
iniciales con asignación de B y 64 de los 134 de A. Son casos útiles
para estudiar en la placa cuánto se equivocan los signos de las
componentes. El estimador de dispersión por sí solo no los comprueba.

## Reproducción

~~~powershell
python -B balance_reader_test.py
python -B balance_metrics.py balance.json
~~~

Se comprobaron los 16 casos de equivalencia del lector antes de iniciar.
Se añadieron tres casos de LAB, PROBE y RUSE mientras se registraba la
serie sin modificar el lector. El archivo de pruebas actual cubre los
19. Los casos de laboratorio son comprobaciones del lector. Todas las
cifras de recepción provienen del ESP32-S3. El segundo comando devuelve
2 por las copias de S8. La consulta de Monogoto dio cero eventos y cero
bytes. Solo se recibió información pública de difusión.

Sol D confirmó el dictamen a partir del formato binario de los
paquetes, sus comprobaciones de integridad y un cálculo independiente
con fracciones. El diagnóstico de las ocho sesiones, incluida la
parcial, cubrió 768 posiciones por subtrama, 32 sondeos y 760 intervalos
positivos de dos pasos. El mínimo observado fue 39,999708 ms y ninguno
superó 40 ms. La huella de balance.json es
`ABDCA455772846D929F6F5153FA8EB8E546899353E8A66448EA837210A53EA92`.
