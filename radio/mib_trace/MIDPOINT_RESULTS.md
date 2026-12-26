# MIDPOINT · Pilotos y dispersión con ambos extremos de la ventana disponibles

[Protocolo registrado](MIDPOINT_PROTOCOL.md) · Lecturas de control (`midpointcheck.json`, archivo local) · [Potencia y dispersión](MIDPOINT_GAIN.md) · [Prefijo y calidad](MIDPOINT_PREFIX.md)

**Validación técnica fallida, 1/2.** Se preservaron las dos ventanas de
104 posiciones sin recorte de los símbolos finales. El segundo barrido
tiene dos registros ausentes en una de las copias del informe. No se
abrió ninguna de las ocho sesiones principales. El primer control
íntegro permite un contraste local de pesos sobre las mismas señales.
La repetibilidad, la magnitud principal y la continuidad permanecen
sin evaluar en este diseño.

## Pilotos y símbolos del primer control

En el ESP32-S3 se midieron las medianas siguientes en 76 pares de
decisiones. T01, T23 y T11 son coherencias de referencias reservadas.
P11B es la proyección real en el último grupo. D0 y D1 miden la
dispersión relativa de las magnitudes de las componentes después de
ecualizar. D11 corresponde al tramo final incluido en D1. L las
resume como (768 D0 + 864 D1) / 1632. La dispersión ignora el signo y
no mide EVM frente a una secuencia transmitida conocida. C mide la
concentración de ganancia en sentido inverso. R compara la dispersión
ponderada por potencia con la original en el tramo final. Se calculan
antes de elegir peso. Definiciones en [GAIN](GAIN_PROTOCOL.md).

La clase indica aceptación estricta por U en el primer dígito y por W en
el segundo. + y − reúnen los éxitos y fallos de cada ruta. Las filas
marginales reutilizan las mismas observaciones que las tres clases.

| Clase | n | T01 | T23 | T11 | P11B | D0 | D1 | D11 | L | C | R | P final / inicial |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 11 | 34 | 0,42670 | 0,61035 | 0,54645 | 0,50105 | 0,37695 | 0,35330 | 0,34735 | 0,36549 | 0,63640 | 0,77168 | 0,86169 |
| 01 | 19 | 0,42180 | 0,48140 | 0,51900 | 0,48990 | 0,41100 | 0,40880 | 0,40910 | 0,41453 | 0,52780 | 0,66683 | 0,85099 |
| 00 | 23 | 0,30140 | 0,42700 | 0,45790 | 0,40670 | 0,45590 | 0,44310 | 0,45510 | 0,46278 | 0,42510 | 0,56628 | 0,83134 |
| U+ | 34 | 0,42670 | 0,61035 | 0,54645 | 0,50105 | 0,37695 | 0,35330 | 0,34735 | 0,36549 | 0,63640 | 0,77168 | 0,86169 |
| U- | 42 | 0,37315 | 0,44885 | 0,47760 | 0,42990 | 0,44095 | 0,42785 | 0,41970 | 0,44026 | 0,49720 | 0,63060 | 0,83458 |
| W+ | 53 | 0,42210 | 0,55370 | 0,54470 | 0,49540 | 0,38780 | 0,36690 | 0,37460 | 0,39006 | 0,57830 | 0,73619 | 0,85508 |
| W- | 23 | 0,30140 | 0,42700 | 0,45790 | 0,40670 | 0,45590 | 0,44310 | 0,45510 | 0,46278 | 0,42510 | 0,56628 | 0,83134 |

Entre ambos aciertos, solo W y ningún acierto la mediana de T11
bajó de 0,54645 a 0,51900 y 0,45790. La de L subió de 0,36549 a
0,41453 y 0,46278. Las dos mitades y el segmento final ordenaron de
igual forma la distorsión. Esta asociación interna admite explicaciones
comunes a pilotos y datos. No demuestra que el predictor de pilotos
origine la distorsión. R fue inferior a la unidad en las 76 lecturas.
La concentración de las desviaciones de magnitud en componentes de
menor potencia estimada aparece incluso entre los aciertos.

## Comparación sobre una misma ecualización

U es el peso anterior y W usa la potencia estimada por pareja de recursos
dividida por su media en la misma época. Se conserva la misma entrada
antes de ponderar y se alterna el orden de las dos decisiones. Se exige
asignación fiable, CRC y UPER. Coincidieron los bytes aceptados en
común. W recuperó 19 de 42 fallos de U sin perder ninguno de sus
34 aciertos. Sobre 80 posiciones programadas hubo 34 y 53 aceptaciones.
Sobre 76 comparables fueron 44,7 % y 69,7 %. No hubo lecturas de clase
10. Los 34 éxitos comunes necesitaron menos iteraciones con W en 19,
las mismas en 11 y más en cuatro.

| Corte | Plan | 11 | 10 | 01 | 00 | Sin asignación | Saldo | Recuperación | Pérdida |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Fase 0 | 40 | 21 | 0 | 8 | 9 | 2 | 8 | 8/17 | 0/21 |
| Fase 4 | 40 | 13 | 0 | 11 | 14 | 2 | 11 | 11/25 | 0/13 |
| Primero U | 40 | 19 | 0 | 9 | 10 | 2 | 9 | 9/19 | 0/19 |
| Primero W | 40 | 15 | 0 | 10 | 13 | 2 | 10 | 10/23 | 0/15 |
| Modo 2 | 80 | 34 | 0 | 19 | 23 | 4 | 19 | 19/42 | 0/34 |
| Paridad 0 | 40 | 13 | 0 | 12 | 13 | 2 | 12 | 12/25 | 0/13 |
| Paridad 1 | 40 | 21 | 0 | 7 | 10 | 2 | 7 | 7/17 | 0/21 |

Hubo 124.032 componentes. Los recortes pasaron de 195 a cuatro y los
ceros de 4.391 a 6.338, con 2.694 nuevos y 747 resueltos. Diez de las
19 recuperaciones ocurrieron sin recorte de U. Reducir recortes por sí
solo no explica todas las recuperaciones. Las 15 identidades disponibles
coincidieron, ocho de U con cuatro aceptaciones y siete de W con seis.
Hubo al menos una identidad y nueve comparaciones por celda. Se
perdieron las asignaciones PH15, 37, 54, 92 y 98, una de ellas de
identidad (92). Se detectaron 99/104, ocho de ellas para calibrar y
91/96 después. En el segundo reinicio no se atribuyen resultados de
ninguno de los pesos.

### Por fase y clase

Las últimas cuatro columnas son cantidades de componentes recortadas
y componentes nulas, sumadas dentro de cada grupo.

| Fase / clase | n | T01 | T23 | T11 | P11B | D0 | D1 | D11 | L | C | R | P final / inicial | Rec. U | Rec. W | Ceros U | Ceros W |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 / 00 | 9 | 0,37950 | 0,44570 | 0,42840 | 0,32630 | 0,43070 | 0,42080 | 0,43430 | 0,43932 | 0,42510 | 0,68954 | 0,82017 | 53 | 3 | 510 | 652 |
| 0 / 01 | 8 | 0,42200 | 0,46070 | 0,48930 | 0,47320 | 0,40900 | 0,39315 | 0,38395 | 0,39929 | 0,50140 | 0,68357 | 0,81964 | 21 | 0 | 462 | 722 |
| 0 / 11 | 21 | 0,44640 | 0,60070 | 0,50130 | 0,49460 | 0,38880 | 0,35320 | 0,34560 | 0,37099 | 0,63460 | 0,78451 | 0,86831 | 12 | 0 | 1298 | 1906 |
| 4 / 00 | 14 | 0,28155 | 0,41450 | 0,47125 | 0,41530 | 0,46600 | 0,45325 | 0,45955 | 0,46651 | 0,41880 | 0,55423 | 0,83760 | 86 | 1 | 745 | 1137 |
| 4 / 01 | 11 | 0,42180 | 0,49490 | 0,54470 | 0,48990 | 0,41270 | 0,42170 | 0,41680 | 0,42777 | 0,52780 | 0,66683 | 0,88050 | 22 | 0 | 658 | 937 |
| 4 / 11 | 13 | 0,39280 | 0,62500 | 0,57620 | 0,50570 | 0,37020 | 0,35340 | 0,36830 | 0,35862 | 0,68870 | 0,77039 | 0,83424 | 1 | 0 | 718 | 984 |

## Integridad y límites físicos

| Reinicio | Y1 de 208 | T1 de 96 | Retraso, ciclos | Nominal | Prefijos | Ajuste con referencia | Inicio final | Márgenes mínimos izq. / der. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 admitido | 208 | 96 | 89 a 121 | 175 a 177 | 46/104 | −44 a −2 | 132 a 177 | 137 / 195 |
| 2 solo diagnóstico | 206 | 96 | 88 a 121 | 175 a 177 | 44/104 | 0 a 33 | 175 a 209 | 182 / 162 |

En el segundo quedaron PH1 y PH2 sin copia de la primera ronda. El
lector registró una trama dañada. La segunda ronda quedó completa.
T1END y Y1END declararon respectivamente 48 y 104 con cero errores.
La comprobación cruzada fue posible en 44/48 parejas de T1 del segundo
control frente a las 48/48 del primero. La segunda copia permite
diagnosticar la geometría en las 104 posiciones sin convertir el
reinicio en válido. No consta en qué punto de la entrega se perdieron
los datos ni si el transporte físico, el controlador o el lector son
la causa.

En cada sesión, las 103 transiciones fueron las siete de calibración a
40 ms y las 96 de diagnóstico a 120 ms, con 590 pasos de 20 ms y 487
omitidos. Los 5.356 intervalos entre pares de marcas por reinicio
resultaron compatibles. En el tramo de diagnóstico se midieron 96 de
286 oportunidades a 40 ms. No fue una prueba de continuidad. Se
reservan para futuros contrastes los 74 prefijos de 96 y los 24
barridos de 104, incluidos los vetados.

## Reproducción y procedencia

El 26 de diciembre de 2026 se verificaron los dos reinicios en la misma
placa y la misma imagen, en la franja de 10:09 a 10:11 UTC. Solo se
leyeron mediciones de difusión pública. La consulta del proveedor
posterior devolvió cero eventos y cero bytes. No se intentaron emisión,
acceso ni autenticación. MicroCore y las salvas permanecieron intactos.

| Archivo | SHA-256 |
|---|---|
| app_main.c generado | 187C8D008DA1E3C76E28598722E2161E1F135DAAF29A369750F06530DF94118E |
| dl_rar.c idéntico al de TWIN | E383DD227741450274D0A85EBB393F0B2D51F5EF7DE57FE4542224FFAEB32BC1 |
| midpoint.elf | 9D7A0B74F39A3AFEC70C8FC914A3123885846011415E878FB12A5CC84C29433A |
| midpoint.bin | 944358ABAB8F9744C9850FDF59502E2D11CD39E41CA3BB3109FFC5C006A2C2B7 |
| midpointcheck.json | DDA653DF999B644FC022ED88AF95A4E73D2979E8ED0433CAD1516835E0592F94 |

El ajuste es local en read_cfi, con adelanto absoluto de 2.850 ciclos
frente a 4.800 en TWIN. La rutina de captura, la predicción de la
marca y el decodificador se mantienen. Se conserva la procedencia
AGPL-3.0-or-later y las revisiones de NoModem y srsRAN documentadas
en [TWIN](TWIN_RESULTS.md). Las siete secciones con contenido del
ELF coincidieron con la imagen y se verificó la flash. En PC se
probaron 16 casos de lectura y 11 de análisis con y sin optimización
de Python. Los ensayos del código C en 32 y 64 bits con y sin
instrumentación de memoria coincidieron. Los controles de PC no
sustituyen los dos reinicios reales.

~~~text
python -B midpoint_metrics.py --self-test
python -B midpoint_quality.py --self-test
python -B midpoint_firmware_test.py $Stage --asan
python -B midpoint_metrics.py midpointcheck.json
python -B midpoint_quality.py midpointcheck.json
~~~

El rechazo del control es el resultado esperado de las dos últimas
lecturas. Conservar el archivo y no abrir las series de MIDPOINT.

## Dictamen de Sol D

PASS de revisión de alcance, geometría del primer control, medición
descriptiva y conservación del historial. FAIL de transporte, un
control válido de dos. Sol verificó independientemente las filas
Y1 y T1, CRC y vínculos, sus seis grupos, las 20 referencias compartidas
restauradas, 32 combinaciones de límites en ambos modos de Python,
imágenes y dependencias y los contrastes históricos. La aplicación RX
desactiva TX. La biblioteca PHY incluye rutinas TX. La verificación de
la aplicación y de sus símbolos no mide las emisiones físicas.
