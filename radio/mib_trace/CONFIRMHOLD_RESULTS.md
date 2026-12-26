# CONFIRMHOLD · Pilotos y dispersión en recepción continua

[Protocolo anterior a las mediciones](CONFIRM_PROTOCOL.md) · [Selección independiente](CONFIRM_RESULTS.md)

Se aplicó el método temporal a las 96 oportunidades consecutivas
posteriores a las ocho de calibración de cada reinicio. Son cuatro
barridos físicos nuevos del ESP32-S3 en recepción pasiva de SIB1.
La primera y la última posición evaluadas de cada barrido distan
aproximadamente 3,8 s. Los reinicios interrumpen la observación.

**Continuidad de lectura PASS en los cuatro barridos. Cadencia FAIL
por un ciclo de exceso. Resultado conjunto FAIL.** No se habilita
ENDURANCE. Se conserva el protocolo sin sustituciones.

## Resultados por sesión

Una pareja cuenta una vez si al menos una lectura pasa CRC, validación
de estructura y controles de asignación. Las fases 0 y 4 corresponden
a RV0 y RV3. Las fases 2 y 6 corresponden a RV2 y RV1.

| Sesión | Fases | Fiables de 96 | Lecturas válidas | Primeras de 48 | Segundas sin sumar | Sumas válidas | Parejas de 48 | Racha máxima | Intervalos de 95 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0, 4 | 96 | 89 | 44 | 41/44 | 4/4 | 48 | 1 | 95 |
| 2 | 2, 6 | 94 | 72 | 31 | 27/32 | 14/15 | 46 | 2 | 94 |
| 3 | 0, 4 | 91 | 85 | 44 | 40/45 | 1/1 | 47 | 4 | 95 |
| 4 | 2, 6 | 96 | 87 | 40 | 39/40 | 8/8 | 48 | 1 | 95 |
| Total | | 377/384 | 333/384 | 159/192 | 147/161 | 27/28 | 189/192 | 4 | 379/380 |

De las 51 oportunidades perdidas, siete carecían de asignación de
confianza y 44 fallaron el CRC. No hubo rechazos de estructura tras
pasar el CRC. Se aceptaron las dos lecturas en 144 parejas, únicamente
la primera en 15, únicamente la segunda en 30 y ninguna en 3. En 27
de las 30 se sumaron las dos observaciones. Una suma válida no revela
qué habría pasado al decodificar exclusivamente la segunda.

Completos los 48 bloques fijos y las 356 ventanas móviles de ocho.
Las 43 rachas comprenden 37 de longitud uno, cinco de dos y una de
cuatro. Los índices PH empiezan en cero y el tramo evaluado empieza
en PH8. En cada racha a–b los bordes válidos son a−1 y b+1. Aquí
no hubo rachas abiertas. El programa de diagnóstico enumera sus
medidas y las de los dos bordes, con fase, RV, giro y ceros.

| Sesión | Rachas de oportunidades perdidas |
|---|---|
| 1 | 19, 25, 27, 30, 46, 76, 90 |
| 2 | 38, 52, 54, 58, 60–61, 63–64, 66, 68, 70, 72, 75, 77, 82, 84, 88, 91, 94, 96, 98–99, 101–102 |
| 3 | 9–12, 17–18, 23, 45, 56, 87, 101 |
| 4 | 13, 30, 38, 74, 76, 80, 82, 84, 94 |

## Calidad tras ecualizar

T indica coherencia de los pilotos de validación. Un valor alto es
favorable. D mide dispersión de magnitudes de las componentes antes
de cuantizar y un valor bajo es favorable. D omite la información de
signo. Tampoco identifica por sí sola el origen físico del error.
Los pares de cifras son medianas de las primeras lecturas fiables,
acierto frente a fallo. Las cuatro primeras sin asignación fiable
se mantienen en los objetivos de cobertura y se excluyen de las
medianas de calidad.

| Sesión | Acierto / fallo | T11 | D11 | T23 | D1 | T01 | D0 |
|---|---:|---|---|---|---|---|---|
| 1 | 44 / 4 | 0,63070 / 0,55905 | 0,32695 / 0,42815 | 0,68310 / 0,76520 | 0,32745 / 0,42475 | 0,55095 / 0,54040 | 0,37190 / 0,44325 |
| 2 | 31 / 16 | 0,57110 / 0,47515 | 0,35390 / 0,39280 | 0,64440 / 0,50265 | 0,35790 / 0,41665 | 0,41820 / 0,45260 | 0,39130 / 0,45315 |
| 3 | 44 / 1 | 0,61435 / 0,41650 | 0,33165 / 0,45580 | 0,71645 / 0,58750 | 0,33285 / 0,44430 | 0,57835 / 0,48500 | 0,36120 / 0,47940 |
| 4 | 40 / 8 | 0,59060 / 0,62665 | 0,35355 / 0,46445 | 0,71530 / 0,74510 | 0,35185 / 0,44790 | 0,52130 / 0,45155 | 0,37195 / 0,41360 |
| Agrupado | 159 / 29 | 0,6109 / 0,5364 | 0,3410 / 0,4150 | 0,6972 / 0,5948 | 0,3369 / 0,4239 | 0,5434 / 0,4624 | 0,3731 / 0,4446 |

D0, D1 y D11 fueron superiores en los fallos en los cuatro reinicios.
T11, T23 y T01 fueron inferiores en los fallos en tres, dos y tres
reinicios, respectivamente. S3 solo tuvo un fallo con primera asignación
fiable. S4 ilustra la discrepancia entre pilotos finales favorables y
dispersión elevada en esos mismos fallos.

### Sesiones con y sin pérdidas de parejas

Las sesiones 1 y 4 recuperaron las 48 parejas. Las sesiones 3 y 2
perdieron una y dos respectivamente. Al comparar las medianas de
todas las primeras fiables entre reinicios de la misma fase, S1 frente
a S3 y S4 frente a S2, D11 y D1 fueron menores y T11 fue mayor en
el reinicio sin pérdidas en ambos contrastes. T23, T01 y D0 solo
favorecieron al reinicio sin pérdidas en uno de los dos. Los dos
contrastes son descriptivos y la diferencia de D11 para la fase
0 fue muy pequeña.

| Sesión | Fiables | T11 | D11 | T23 | D1 | T01 | D0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 48 | 0,62695 | 0,33060 | 0,68955 | 0,32895 | 0,5500 | 0,37565 |
| 3 | 45 | 0,61350 | 0,33230 | 0,71520 | 0,33340 | 0,5755 | 0,36240 |
| 4 | 48 | 0,59920 | 0,36080 | 0,72180 | 0,35720 | 0,5035 | 0,38415 |
| 2 | 47 | 0,54580 | 0,37290 | 0,61560 | 0,37700 | 0,4428 | 0,41160 |


### Cruces con resultados diferentes en condiciones comparables

Se cruzaron únicamente observaciones con igual sesión, método, fase,
RV, posición y anchura de recursos, tamaño de bloque y CFI. Las filas
comparten observaciones. No son 1.036 intentos independientes. Esta
tabla corresponde a las primeras fiables.

| Indicadores | Ambos a favor del acierto | Solo T | Solo D | Ninguno | Algún empate |
|---|---:|---:|---:|---:|---:|
| T11 y D11 | 604 | 82 | 316 | 33 | 1 |
| T23 y D1 | 538 | 38 | 411 | 48 | 1 |
| T01 y D0 | 496 | 81 | 395 | 63 | 1 |

En los 316 cruces donde solo D11 favoreció al acierto aumentaron los
ceros en la lectura fallida en 128 y el giro absoluto en 177. Las
159 primeras aceptadas tuvieron 8.680 ceros de 259.488 componentes.
Las 29 fallidas tuvieron 1.595 de 47.328. Dar igual peso a los estratos
mixtos y después a cada sesión produjo las diferencias siguientes.
Un valor positivo de D significa más dispersión en el fallo.

| Fallo menos acierto | Sesiones con contraste | Cruces | ΔT11 | ΔD11 | ΔT23 | ΔD1 | ΔT01 | ΔD0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Primera | 4/4 | 1.036 | −0,08312 | +0,08902 | −0,02715 | +0,08848 | −0,03346 | +0,08591 |
| Segunda sin suma | 4/4 | 497 | −0,06117 | +0,04370 | −0,03239 | +0,05165 | −0,06020 | +0,08840 |
| Segunda con suma | 1/4 | 14 | +0,00572 | −0,10759 | −0,08454 | −0,09455 | +0,12101 | −0,10876 |

El último contraste describe un solo fallo frente a 14 recuperaciones
en S2. Las otras 13 recuperaciones se quedaron sin contraparte en sus
respectivos reinicios. Ese contraste aporta una pista que necesita
prueba independiente.

## Localización de las pérdidas

- S2, PH60 y PH61. D0 de 0,6614 y D11 de 0,4732 en la primera,
  con fallo de CRC. Faltó la asignación de la segunda.
- S2, PH98 y PH99. La primera presentó T11 de 0,2731 y D11 de 0,6120.
  La segunda presentó T11 de 0,5616 y D11 de 0,2974. D1 pasó de
  0,6155 a 0,3091. Falló el CRC después de combinar. Solo se decodificó
  la suma. No se conoce el resultado de la segunda por separado.
- S3, PH10 y PH11. Primera sin asignación y segunda con fallo de CRC.
  La racha máxima abarcó PH9–PH12. Sus dos bordes válidos tuvieron
  T11 y D11 de 0,6015 y 0,3873 en PH8 y 0,5433 y 0,3883 en PH13.
  Entre las tres lecturas fiables fallidas de esa racha, PH9 dio
  T11 bajo de 0,3162 con D11 de 0,3261. En PH12 ambos se degradaron,
  T11 de 0,4165 y D11 de 0,4558.

La calidad evolucionó durante el barrido. En los cuatro tramos seguidos
de 24 lecturas de S2 se aceptaron 24, 21, 13 y 14. Las medianas de D11
de las primeras fiables fueron 0,3420, 0,3593, 0,38935 y 0,3947. En
S3 las primeras fiables tuvieron medianas de 0,3594, 0,31105, 0,3175 y
0,3354 y los aciertos subieron de 17 en el primer tramo a 23, 23 y 22.
No todas las pérdidas ocurrieron al final de un barrido.

## Controles y cadencia

Se verificaron los 832 paquetes Y1 de las dos rondas, 416 inspecciones
en SF5, 416 en SF6, 16 sondeos y los controles de comunicación y de
asignación. No hubo veto de interpretación final. En las 32 posiciones
de calibración se verificaron 30 asignaciones y 19 aceptaciones.
Los 28 intervalos iniciales y las cuatro transiciones estuvieron dentro
del plazo. TR1 está ausente conforme al protocolo para 48 parejas.

Los 380 intervalos medidos dentro del método temporal tuvieron dos
pasos. De 9.599.930 a 9.600.001 ciclos con mediana de 9.599.968. En S2,
PH39 a PH40, el anticipo pasó de 4.710 a 4.679 ciclos. Al sumar la
variación al intervalo observado se reconstruyen 9.599.970 ciclos
de malla. La medición observada superó el máximo por un ciclo, unos
4,17 ns en el reloj del receptor. Esto mantiene el fallo de cadencia.
PH39 y PH40 se aceptaron sin suma. La condición no coincidió con los
fallos de CRC de las parejas perdidas. El origen del cambio en el
anticipo no queda establecido.

## Reproducción

Se generó la imagen con el enlace descendente idéntico al de CONFIRM.
Frente a SCRATCHHOLD, la única diferencia en app_main.c se localiza en
la cesión de un tick después de cada línea Y1 durante el informe final.
Se comprobaron el ELF y la partición de aplicación escrita en la placa.
Las once pruebas locales del lector y las del diagnóstico quedaron
separadas de los datos de radio.

| Artefacto | SHA-256 |
|---|---|
| CONFIRM_PROTOCOL.md | `172211B4C3F8A1A8373D366E47672F8103FCA8691C0A9E33856AAAA0535D9AC4` |
| app_main.c | `27AF3E908F183D99837631687A13E8EF507BEA57BAC7F3345B094005E319DC1C` |
| dl_rar.c | `8C8F0D9AC7817EC85826DEB58E866A309ABCE15A90733A007B81969C69D663CF` |
| confirmhold.elf | `9F7672A7688066E6FDBE40752EF63E6DA55D3D5A09F74FB7DC1C4061ED422478` |
| confirmhold.bin | `707103C498D21FA286E46A2EC8E183A60DEC2293A938DBA023D552BAFBC9D594` |
| confirmhold.json | `AFD6597DBC5F6BB347FA442C158AA92178602537CF871EF1578BD585D2456D1C` |

~~~powershell
python -B confirmhold_metrics.py --self-test
python -B confirmhold_gaps.py --self-test
python -B confirmhold_metrics.py confirmhold.json
python -B confirmhold_gaps.py confirmhold.json
~~~

El tercer comando debe devolver 2 por el exceso de un ciclo. El cuarto
muestra las rachas, resultados y contrastes sin tratar el éxito de
integridad como aprobación del ensayo. Solo se recibió difusión pública
sin transmitir, cargar perfiles ni extraer contenido. Monogoto informó
cero eventos y ninguna sesión de datos en la ventana consultada.

## Revisión independiente

Sol D reprodujo por separado el informe desde los agregados y las
dos rondas Y1, incluidos CRC y orden de las 832 líneas. Verificó las
9.048 referencias retenidas de s11, sin actualizaciones, e identificó
46 tramos distintos de 96 posiciones entre el control, la selección y
la continuidad. Confirmó la concordancia entre ELF, imagen y registro.
El dictamen fue PASS de integridad y de continuidad en 4/4, FAIL de
cadencia y del criterio conjunto. Esta evidencia cubre tramos de
3,8 s y aún se desconoce la causa física de la distorsión.
