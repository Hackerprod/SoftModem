# TWIN · Qué cambia sobre los mismos símbolos

[Protocolo previo](TWIN_PROTOCOL.md) · [Contrastes por fase](TWIN_PHASE.md) · [Evolución de las sesiones](TWIN_SESSIONS.md) · Dos controles físicos (`twincheck.json`, archivo local)

**Control técnico FAIL, 1/2.** Ninguna serie principal abierta. El
control íntegro contiene 79 asignaciones comparables. En esas mismas
entradas la ruta U aceptó 50 y W aceptó 75. W mantuvo las 50 lecturas
de U y recuperó 25 más. Esto motiva una prueba en más sesiones. Los
requisitos para afirmar repetibilidad y magnitud siguen sin evaluar.

## Qué midió la placa

Se verificó la misma aplicación de recepción en el ESP32-S3, con
un solo recorrido de ecualización por posición y dos llamadas al
decodificador por asignación completa de diagnóstico. U usa el peso original. W usa la potencia estimada de
la pareja de recursos dividida por su media para la misma época del
estimador. Los dos recorridos usan los mismos símbolos, máscaras y
comprobaciones de CRC y UPER, con orden alterno. Las componentes y los
signos se descartan. Las identidades repiten un solo método y no se
cuentan en el contraste. En los dos reinicios se observaron 416/416
Y1 y 192/192 T1 con el mismo cuerpo en ambas rondas, CRC y enlaces
correctos. La primera sesión notificó tres errores internos T1.

| Control | Asignación detectada tras calibrar | Identidades comprobadas | Dos métodos | Ausencias entre comparaciones | Fallos técnicos | Admitido |
|---|---:|---:|---:|---:|---:|---|
| 1, fases 0 y 4 | 88/96 | 15/16 | 70/80 | 7 | 3 | No |
| 2, fases 2 y 6 | 95/96 | 16/16 | 79/80 | 1 | 0 | Sí |

Las 15 identidades disponibles del primero coinciden, seis con y
nueve sin aceptación. En el segundo coinciden las 16, nueve con y
siete sin aceptación. En el primero, 85 de las 88 asignaciones
tras calibrar fueron de confianza. En ambos reinicios se respetaron las siete
transiciones de calibración de 40 ms y las 96 de 120 ms de diagnóstico,
590 pasos de 20 ms cada uno. El tramo PH8 a PH103 duró 11,399953 y
11,399955 s. Con esta separación se miden 96 de 286 oportunidades
por tramo y se dejan 190 sin observar. La integridad técnica solo
admite el segundo reinicio, con 104 inspecciones de cada subtrama,
cuatro sondeos y las 103 transiciones verificadas. Se mantienen las
exigencias de continuidad de 40 ms en vigor.

## Cómo cambió la decisión

Primer dígito U, segundo W. El control 1 se muestra únicamente para
diagnosticar el instrumento. Sus lecturas completas nunca se suman al
control 2 ni se admiten en una comparación principal. En cada una de
las comparaciones medibles las entradas al turbo fueron diferentes.
Las 79 comparaciones del control 2 usaron la misma clase de reserva
temporal en ambas llamadas.

| Control y fase | Ambas | Solo U | Solo W | Ninguna | Ceros U / W | Nuevos / recuperados |
|---|---:|---:|---:|---:|---:|---:|
| 1 vetado, 0 | 17 | 0 | 10 | 8 | 2086 / 3214 | 1433 / 305 |
| 1 vetado, 4 | 19 | 0 | 8 | 8 | 1959 / 2978 | 1382 / 363 |
| 2 válido, 2 | 23 | 0 | 13 | 3 | 2377 / 3398 | 1393 / 372 |
| 2 válido, 6 | 27 | 0 | 12 | 1 | 2462 / 3534 | 1425 / 353 |

En el segundo control, las 25 recuperaciones se repartieron entre
las 39 comparaciones que empezaron con U (11) y las 40 que empezaron
con W (14). Una oportunidad U primaria quedó sin asignación en PH48.
La recuperación es 25/29 y la pérdida es 0/50. Se verificaron 50 y 75
aceptaciones de 80 programadas, 50 y 75 de 79 comparables. Entre los
50 aciertos comunes, W requirió menos iteraciones en 34, las mismas
en 16 y más en ninguno. No se deducen plazos de procesamiento de ese
recuento. En el primer control diagnóstico fueron 10 y 8 recuperaciones
según el orden, con 29 reducciones y siete empates de iteraciones en
sus 36 aciertos comunes.

## Calidad de pilotos y distorsión después de ecualizar

Medianas entre las comparaciones con ambas decisiones observadas.
Se atribuye a ambos métodos la misma medición de canal previa a los
pesos. T01, T23 y T11 son coherencias de pilotos reservados. D0, D1 y
D11 son dispersiones de magnitud y L combina D0 y D1 por número de
componentes. D11 forma parte de D1. No se dispone de los símbolos
transmitidos de referencia para medir EVM. Las definiciones de C y R
se conservan en [GAIN](GAIN_PROTOCOL.md).

| Control y clase | n | T01 | T23 | T11 | D0 | D1 | D11 | L | C | R |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 vetado, ambas | 36 | 0,41775 | 0,69190 | 0,51060 | 0,37685 | 0,36815 | 0,37025 | 0,36977 | 0,59450 | 0,73970 |
| 1 vetado, solo W | 18 | 0,42725 | 0,51905 | 0,60760 | 0,42790 | 0,39160 | 0,38680 | 0,40745 | 0,49745 | 0,64747 |
| 1 vetado, ninguna | 16 | 0,35200 | 0,43570 | 0,42515 | 0,47880 | 0,45060 | 0,40960 | 0,46683 | 0,50025 | 0,68432 |
| 2 válido, ambas | 50 | 0,53830 | 0,59155 | 0,57170 | 0,37950 | 0,36510 | 0,36395 | 0,37229 | 0,67370 | 0,77998 |
| 2 válido, solo W | 25 | 0,50500 | 0,61000 | 0,55880 | 0,41360 | 0,42000 | 0,39320 | 0,43044 | 0,46970 | 0,63331 |
| 2 válido, ninguna | 4 | 0,41825 | 0,45835 | 0,47095 | 0,41925 | 0,40510 | 0,42200 | 0,41468 | 0,57375 | 0,68112 |

En el segundo control, las 25 que recuperó W tenían mayor dispersión
combinada y ganancia más concentrada que las 50 que aprobaban con
ambas rutas. El piloto T23 era incluso mayor entre las recuperadas.
Las cuatro que siguieron sin pasar tenían peores medianas de T01,
T23 y T11 y mayor D11 que las recuperadas. Su L era menor que la de
las recuperadas. No hay un umbral de dispersión que se pueda deducir
de esta tabla. El control es pequeño y solo cubre dos fases.

En las 79 comparaciones del segundo control, R fue inferior a uno
en las 79. Sobre 128.928 componentes, los recortes bajaron de 90 a 2 y
los ceros pasaron de 4.839 a 6.932. Solo 15 de las 25 recuperadas
tenían algún recorte en U. Las otras diez mejoraron sin recorte en U. Los pesos modifican también la confianza relativa
y las sumas dentro de la lectura. El registro no permite aislar el
efecto de cada cambio. Las 70 comparaciones descriptivas del control
vetado tuvieron 202 frente a 8 recortes en 114.240 componentes,
4.045 frente a 6.192 ceros y siete recuperaciones sin recorte inicial.
No se ejecuta el contraste de las ocho sesiones con estos controles.

## Por qué se excluye el primer reinicio

Se reconstruyó el punto de inicio utilizado en cada lectura a partir
del reloj de 240 MHz y las decisiones del prefijo cíclico. El índice
nominal en la escala de 15,36 MHz es el entero más próximo a offset ×
8/125. Al sumarle la corrección cp se obtiene el inicio utilizado en el
receptor. En esta aplicación cada captura tiene 16.380 posiciones en
la escala de entrada de 16 MHz, numeradas de 0 a 16.379.

En el código C generado, sym_offsets sitúa la última componente de la
FFT del símbolo 13 en inicio + 15.359. El interpolador requiere como
último índice bruto ceil((inicio + 15.359) × 25 / 24).
Para no exceder el banco se exige inicio ≤ 364. Se comprobaron las
208 posiciones. Estas son las únicas tres que excedieron el límite,
junto con dos controles dentro del margen.

| PH del control 1 | Nominal | Corrección | Inicio | Último índice requerido | Margen en muestras de entrada |
|---|---:|---:|---:|---:|---:|
| 92 | 300 | 64 | 364 | 16379 | 0 |
| 100 | 300 | 66 | 366 | 16381 | −2 |
| 101 | 301 | 64 | 365 | 16380 | −1 |
| 102 | 301 | 65 | 366 | 16381 | −2 |
| 103 | 301 | 61 | 362 | 16377 | +2 |

En las tres había asignación de control y el prefijo se consideró
detectado. La comprobación de cobertura en dl_rar.c marca GAP_PARTIAL,
deja QUAL.invalid, no termina SPAN y sale antes del turbo. T1 informa
estado técnico primario 10 y secundario 0. El valor cero en los campos
de dispersión de esas filas es inválido. El lector mantiene el veto
del reinicio entero por la discrepancia entre grant y trust en PH100.
La causa de que la ventana resulte insuficiente queda localizada.
Los datos no identifican por qué el estimador hizo esa corrección ni
permiten distinguir por sí solos deriva física y selección del pico.

En los 70 barridos anteriores entre SPAN y GAIN, incluidos los vetados
para este inventario técnico, hubo 2.514 posiciones con detección del
prefijo y asignación. Sus correcciones iban de −48 a +35. En los dos
controles nuevos hubo 85 con ambas propiedades, de −25 a +66. En la
primera serie el margen mínimo fue de 30 muestras de entrada, en la
segunda de −2. Para una nueva medición conviene centrar la ventana
con la geometría real del banco y comprobar ambos extremos. Mantener
el límite de cobertura del símbolo, el veto de los tres errores y la
misma definición de una lectura válida.

La comprobación de cobertura es posterior al recorrido de la rejilla.
En las tres constan 1.632 componentes procesadas y tail16 quedó sin
publicar. La salida negativa incrementó pre=3 antes de agregar los
contadores parciales por clase. El contador xs=0 de agotamientos no
incluye esos tres errores técnicos. Ambos controles tenían ocho
asignaciones de calibración. Las 93 y 103 asignaciones de confianza,
incluida la calibración, tenían la geometría de [TWIN_PHASE](TWIN_PHASE.md).

## Reproducción e integridad

~~~text
python -B twin_metrics.py --self-test
python -B twin_quality.py --self-test
python -B twin_sessions.py --self-test
python -B twin_firmware_test.py $Stage --asan
python -B twin_metrics.py twincheck.json
python -B twin_quality.py twincheck.json
~~~

Los dos últimos comandos devuelven código 2. No se crea una serie
para reemplazar el control. Los detalles del primer reinicio de
este informe son una lectura aparte de los dos ejemplares completos
de T1 e Y1. Para reproducir sus totales de diagnóstico, comprobar
ambos CRC, enlaces, índices e identidades, apartar explícitamente
las tres filas con estado técnico y las ocho sin asignación, y usar
el bit de orden para colocar los dos estados en orden U y W. Nunca
editar el estado de esa sesión para pasar los validadores.

Los 27 casos del lector, 15 del diagnóstico de calidad y nueve de
sesiones pasaron en Python normal y optimizado. Los informes físicos
del lector y de calidad coincidieron en ambos modos. En el banco del
PC se compararon 5.520 combinaciones de dematch para 92 tamaños y
cuatro RV, 552 vectores del turbo, 1.104 identidades, 368 casos JOIN,
48 salidas de limpieza y 44 barridos del transporte, incluidos 176
errores T1 deliberados. En 32 y 64 bits con y sin AddressSanitizer
se obtuvo la misma huella de transporte. Hay avisos de conversión y
signo en el banco de MSVC heredado. Estos controles de software no
aportan observaciones físicas.

La aplicación procede del generador local DUAL, [GAIN](GAIN_RESULTS.md)
y [SOLOARENA](SOLOARENA_RESULTS.md), conservando la procedencia y
licencias del código de NoModem y srsRAN detalladas en esos informes
y en [GAIN_HISTORY](GAIN_HISTORY.md). TWIN añade la entrega doble en
una sola pasada, la protección de memoria, el plan, las comprobaciones
y la telemetría. No se incorporó otra implementación de la radio.
El generador compara las dos fuentes previas y las de salida. Se
verificaron las siete secciones cargables respecto a la imagen y
la aplicación se escribió y verificó a partir de 0x10000. No se
cambiaron MicroCore ni las salvas. No se usaron credenciales celulares
en la placa, llamadas a transmisión ni datos de abonados. No se midió
emisión con equipo externo. La consulta de Monogoto durante los dos
controles indicó cero eventos, cero bytes y sin sesión de datos.

| Archivo | SHA-256 |
|---|---|
| app_main.c | `AEA46C56D460B14FA52ECF07947034B718CBBFBB17E28ABF820808966433ACCB` |
| dl_rar.c | `E383DD227741450274D0A85EBB393F0B2D51F5EF7DE57FE4542224FFAEB32BC1` |
| twin.elf | `D15E76926FED14171EC1B099F07CEC41B758319DB28B8B85993959CF6ACBE87C` |
| twin.bin | `7B0AEFDC0F3FD6AB7CF09FA844BF57723BD226560739CCBA40BD22DDF705FF42` |
| twincheck.json | `5ABFDA4D9B9E8DD933BE7D032083518788E670ADB58B6EC801D449C6A285410E` |

## Validación D

Sol reconstruyó las 416 filas Y1 y 192 T1 y sus enlaces, los 5.356
pares de instantes de cada control y los 6.528 índices de las cuatro
fases. Verificó la separación de resultados, el contraste histórico,
los 70 prefijos y los 20 barridos anteriores, las huellas y los límites
que explican los tres rechazos anteriores al turbo. Confirmó los
51 casos en los dos modos de Python. Control técnico fallido con un
reinicio aprobado de los dos previstos. Los controles de la placa y la
consulta al proveedor se realizaron por separado por el coordinador.

La base de NoModem es `961c3ac1c07193c6ed492eb3cc1704ffa9005651`,
las cabeceras de srsRAN están documentadas en
[el origen de las dependencias](../sib21/README.md) con revisión
`cc8f48a78464c4f1ac70201073279296caa827fd`, AGPL-3.0-or-later.
La referencia conceptual de GAIN es
`9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a`. El banco local de 16 archivos
del turbo tiene huella
`e25acb711d7e24010a625ef0f993eddf1aa0080deecbbc559057ca09a0b84a26`.
Ambas vías emplean el mismo decodificador. El contraste es entre pesos.
