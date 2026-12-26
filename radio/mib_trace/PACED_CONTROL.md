# PACED · Controles de entrega y medidas de calidad

[Diseño congelado](PACED_PROTOCOL.md) · Registro de los dos controles (`pacedcheck.json`, archivo local) · [Qué mide la dispersión ponderada](PACED_WEIGHTED.md)

**Control técnico PASS 2/2**. Dos reinicios físicos del ESP32-S3 el
26 de diciembre de 2026 entre 10:28:35 y 10:29:42 UTC. Ambas rondas
íntegras de T1 y Y1 en los dos. Estos reinicios no aportan votos ni
se suman a la comparación principal. La entrega íntegra no identifica
la causa de las pérdidas anteriores.

| Control | Fases | Asignación en 104 | Prefijos | Ajuste con detección | Inicio | Márgenes mínimos izq. / der. | Identidades | Comparables |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| K1 | 0 y 4 | 104 | 56 | 0 a 20 | 175 a 196 | 182 / 175 | 16/16 | 80/80 |
| K2 | 2 y 6 | 101 | 33 | −18 a −2 | 159 a 175 | 165 / 195 | 16/16 | 77/80 |

Se verificaron 416/416 líneas Y1 y 192/192 T1, 208 inspecciones de
cada subtrama, ocho sondeos y 206 transiciones del calendario. Los
retrasos de la marca fueron de 88 a 126 ciclos. Los 190 intervalos
interiores de diagnóstico fueron de 28.799.852 a 28.799.918 ciclos.
Cada tramo duró aproximadamente 11,4 s. Se observaron 96 de 286
oportunidades a 40 ms por reinicio. El salto de seis pasos se
programó para comparar a partir de la misma ecualización. No es
una prueba de continuidad. Se mantuvieron los 74 prefijos de 96
y 24 barridos de 104 de los antecedentes.

## Decisión y calidad

Los 32 controles de identidad coincidieron, 30 con aceptación y dos
con rechazo en ambas llamadas. En las 157 comparaciones de las 160
programadas la decisión fue efectiva en ambos métodos. K2 perdió la
asignación en PH25, PH73 y PH74. Se usa el primer dígito para U, el
segundo para W. Se mantuvieron idénticos para ambos los valores de
T01, T23, T11 y P11B de los pilotos de validación, las dispersiones
D0, D1, D11 sobre magnitudes ya ecualizadas y el resto de indicadores
de la señal anteriores a la cuantización.

| Control | 11 | 10 | 01 | 00 | Sin asignación | U | W | Recuperadas | Perdidas |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| K1 | 62 | 1 | 8 | 9 | 0 | 63/80 | 70/80 | 8/17 | 1/63 |
| K2 | 71 | 0 | 5 | 1 | 3 | 71/77 | 76/77 | 5/6 | 0/71 |

W recuperó 13 y perdió una. Las seis recuperaciones sin recorte en
U y la única pérdida sin recorte en ambos indican que la diferencia
entre métodos también alcanza a componentes sin saturación previa.
La pérdida fue PH77 de K1 con T11 de 0,6934, D0 de 0,4320 y D11 de
0,3440. La correlación de pilotos al final puede ser buena incluso
cuando no se logra la decisión. Una observación no localiza la causa
del fallo. En 256.224 componentes los recortes pasaron de 48 a cero
y los ceros de 9.167 a 11.732, con 3.921 nuevos y 1.356 recuperados.

Las medianas se presentan por fase y clase. 0 y 4 corresponden a K1.
2 y 6 corresponden a K2. Rec. cuenta componentes con recorte y los
ceros también son sumas por grupo.

| Fase / clase | n | T01 | T23 | T11 | P11B | D0 | D1 | D11 | L | C | R | P final / inicial | Rec. U | Rec. W | Ceros U | Ceros W |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 / 00 | 7 | 0,44010 | 0,58940 | 0,48960 | 0,39930 | 0,40770 | 0,38450 | 0,39000 | 0,39965 | 0,60310 | 0,82580 | 0,90257 | 3 | 0 | 466 | 653 |
| 0 / 01 | 5 | 0,43140 | 0,56120 | 0,59950 | 0,59650 | 0,44270 | 0,40820 | 0,41390 | 0,43575 | 0,37410 | 0,64990 | 0,87873 | 5 | 0 | 303 | 465 |
| 0 / 11 | 28 | 0,53405 | 0,65010 | 0,55070 | 0,53845 | 0,37315 | 0,36125 | 0,35625 | 0,36590 | 0,68880 | 0,74751 | 0,90267 | 12 | 0 | 1582 | 2120 |
| 2 / 01 | 2 | 0,48175 | 0,70475 | 0,69340 | 0,65100 | 0,43850 | 0,39140 | 0,37085 | 0,41356 | 0,49385 | 0,66060 | 1,04081 | 0 | 0 | 116 | 159 |
| 2 / 11 | 37 | 0,47410 | 0,68610 | 0,61150 | 0,57780 | 0,35350 | 0,33380 | 0,33820 | 0,34395 | 0,79100 | 0,83025 | 0,84645 | 4 | 0 | 2232 | 2637 |
| 4 / 00 | 2 | 0,48230 | 0,59200 | 0,43530 | 0,39080 | 0,40520 | 0,40795 | 0,39090 | 0,40666 | 0,57540 | 0,73356 | 0,76580 | 0 | 0 | 121 | 173 |
| 4 / 01 | 3 | 0,45160 | 0,51940 | 0,37520 | 0,37470 | 0,53860 | 0,34290 | 0,33890 | 0,45717 | 0,75640 | 0,85582 | 0,82294 | 8 | 0 | 169 | 250 |
| 4 / 10 | 1 | 0,47120 | 0,45290 | 0,69340 | 0,69250 | 0,43200 | 0,36420 | 0,34400 | 0,39611 | 0,51530 | 0,76219 | 1,13785 | 0 | 0 | 58 | 76 |
| 4 / 11 | 34 | 0,54210 | 0,63365 | 0,56635 | 0,48465 | 0,36770 | 0,35195 | 0,35190 | 0,35886 | 0,72510 | 0,79556 | 0,82782 | 1 | 0 | 1953 | 2464 |
| 6 / 00 | 1 | 0,30140 | 0,46930 | 0,48160 | 0,47910 | 0,39840 | 0,37880 | 0,41310 | 0,38802 | 0,67750 | 0,70692 | 0,63652 | 1 | 0 | 63 | 74 |
| 6 / 01 | 3 | 0,40250 | 0,53330 | 0,52860 | 0,52630 | 0,46370 | 0,41910 | 0,41800 | 0,46211 | 0,55230 | 0,58404 | 0,88251 | 9 | 0 | 171 | 268 |
| 6 / 11 | 34 | 0,50205 | 0,62555 | 0,57160 | 0,54730 | 0,36005 | 0,34545 | 0,34290 | 0,35333 | 0,73445 | 0,79798 | 0,90950 | 5 | 0 | 1933 | 2393 |

## Control independiente de los cambios

El código fuente fuera de las esperas del informe se recuperó byte
por byte al retirar el bloque de cálculo y las cuatro sustituciones
de PACED en app_main.c y se verificó la identidad de dl_rar.c con
TWIN y MIDPOINT. El ELF contiene las cuatro esperas de 27 ticks y el
adelanto de captura de 2.850 ciclos. La aplicación enlazada tiene
direcciones distintas y una huella diferente a MIDPOINT. Las siete
secciones con contenido y la huella interna del ELF coincidieron con
la imagen producida. Se verificó el contenido grabado. La aplicación
usa la ruta de recepción exclusiva, con las mismas dependencias y
procedencia documentada en [TWIN](TWIN_RESULTS.md). La revisión de
código no equivale a instrumentación física de emisiones.

El banco local verificó 40 informes completos y cuatro parciales,
13.072 pausas por ensayo y ninguna previa al informe. Comprobó 40
intentos sin paquete y 88 cierres, incluso un segundo recorrido con
13.032 escrituras cortas. La huella de la transferencia de control
coincidió con MIDPOINT. Pasó en 32 y 64 bits con y sin comprobación
de memoria. Se corrigió la preparación de un caso de prueba que abría
el contexto del lector anterior en el orden incorrecto. Tras fijar los
archivos se verificaron las 15 pruebas del lector y siete de los
contrastes en Python normal y optimizado. El banco del PC se excluye
del análisis de señal.

| Archivo | SHA-256 |
|---|---|
| PACED_PROTOCOL.md | 56FFE47BBFA914B543E1D22047CEB97D9150AD34744174E3BB92DBC571EA2948 |
| PACED_WEIGHTED.md | DC8D1B448C1BCB568C2ED1668C181820B904740659C509016DFC35EFD6A4790E |
| make_paced.py | 247BAB7DE57DBA1C26B4CB4B5BB813CB0B64032F913C2E83AE9874534A53E183 |
| app_main.c | 1EA305AC18FEE4ACC6EEF1AF493A3884BFCA0B5CC7E58A85DDC9501172AE400F |
| dl_rar.c | E383DD227741450274D0A85EBB393F0B2D51F5EF7DE57FE4542224FFAEB32BC1 |
| paced.elf | 1F93363A87F16ADD73368E4BBBA4A6633D79BAA647AFEFFA81F9C333852AE8DA |
| paced.bin | 1CA4C386D05BE07B0C8C1EC9D39FE505EF97C99A7D70B35995C8D8C51ED3104D |
| pacedcheck.json | E166765902B18FA3EA97602745332224BD6FD75B9FFD81C54086773920AB21ED |

Para repetir las comprobaciones sin acceder a la placa desde la
carpeta del ensayo usar Python con los módulos del entorno del proyecto.

~~~text
python -B paced_firmware_test.py $Stage --asan
python -B paced_metrics.py --self-test
python -B paced_quality.py --self-test
python -B paced_metrics.py pacedcheck.json
python -B paced_quality.py pacedcheck.json
~~~
