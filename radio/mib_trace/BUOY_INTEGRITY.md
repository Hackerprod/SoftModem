# BUOY · Procedencia, memoria e integridad

[Protocolo](BUOY_PROTOCOL.md) · [Comparación retrospectiva](BUOY_BASELINE.md) · [Contrato de medida](FOCAL_WIRE.md)

## Cambio con respecto a FOCAL

El generador parte de make_focal.py e introduce tres cambios
en app_main.c. El almacenamiento de las medidas usa la representación
en bytes de anchors, read_cfi abre el préstamo y la emisión de F1 usa
la vista acotada. Aguarda a que la selección termine de usar las anclas
y se copie por valor. El acceso comprueba los bordes 0 y 959 de la
zona y se desactiva al terminar. Una reapertura sin cierre invalida la
medición. El emisor no interpreta la adquisición si no se abrió el
barrido. El receptor conserva la limpieza final de los 1152 bytes.

En la prueba de generación se revirtieron esos tres cambios en memoria
y se recuperó app_main.c de FOCAL idéntico. También se comprobaron
22 casos de rechazo antes de escribir. El decodificador dl_rar.c
es idéntico a FOCAL, igual que los candidatos de control, el calendario
y los criterios de validación. Misma [procedencia y licencia](FOCAL_INTEGRITY.md)
y [referencia independiente](FOCAL_PROTOCOL.md). No se incorporó código
externo nuevo en este ciclo.

| Imagen | Tabla propia | Tamaño de anchors | Inicio del heap | Tamaño en bytes |
|---|---:|---:|---|---:|
| COAST | 0 | 1152 | 0x3FCA2558 | 525696 |
| FOCAL | 960 | 1152 | 0x3FCA2928 | 527888 |
| BUOY | 0 | 1152 | 0x3FCA2568 | 528032 |

La memoria se comprobó en la tabla de símbolos de los tres ELF.
En BUOY se verificaron las siete secciones con contenido, la huella
del ELF insertada en el descriptor y el resumen interno del binario.
Compilación de recepción exclusiva y verificación de símbolos de radio
sin transmisor, inicio de WiFi ni DAC. Se restauraron los dos archivos
de preparación y se comprobaron sus huellas originales.

## Dependencias del banco

La huella de las fuentes del receptor y del generador de FOCAL sigue
igual a la anterior al primer control de esa imagen. Dos archivos solo
del banco de PC se ampliaron para verificar también MSVC /fp:fast.
Se reejecutó el banco de FOCAL archivado en x86 y x64 con ASan y las
4913 entradas confirmaron las decisiones y méritos originales. Los dos
cambios quedan identificados en PILOTS.sha256 y no forman parte del
firmware de campo.

~~~text
focal_firmware_test.py D3ED2B2CEF1FCAFA8C099005E6880447D100348694E24F2C731C507923BAA585
focal_test_edges.inc DFC06951D902AC50231752AA041250343D0CDB865BD78B7D0D7BF9C5E7BE0ECC
anchor.h 4CD7A7CA14F957F4A377B9109E02AED0E81A42382A631EBFFD644225B32AE4D4
consensus.h 3256E8E07DCAC4709AAF672D4AD7F45FE332DC0CE1DAA0BC2B34B6F7393E85AC
pss.c 41FAC4AF1CF6C511B5B4EB537DC611886C50769F81C4D2ED3DBEFB3062B91432
~~~

El lector comprueba el registro FOCAL anterior sin sumar sondeos ni
barridos. El historial queda inicialmente en 95 prefijos y 45 barridos.
La verificación física excluye los controles técnicos de la serie
principal, conserva cada veto y exige los controles antes de habilitar
el resto. Las pruebas locales de código son del instrumento solamente.

~~~powershell
python -B buoy_firmware_test.py $Stage --asan
python -B -m unittest buoy_reader_test
python -O -B -m unittest buoy_reader_test
python -B buoy_metrics.py --self-test
python -O -B buoy_metrics.py --self-test
python -B buoy_metrics.py buoycheck.json
~~~

Pasaron las nueve pruebas del lector y las cinco del informe, tanto en
modo normal como en modo optimizado. En el banco del instrumento se
comprobaron en MSVC de 32 y 64 bits la primera y la última posición,
la vista íntegra, la cola de 192 bytes, los límites y 925444 intervalos.
Las tres series de 64 barridos produjeron resultados idénticos a FOCAL,
incluidos los cierres, en condiciones iguales. En cada serie se
revisaron 1920 F1, 5736 C1 y 13288 Y1. El nominal admitió los 16
casos previstos. Los otros dos programas rechazaron los 64 intentos
con escritura corta y los 64 con corrupción de F1. Con AddressSanitizer
se impidió el acceso a toda la región antes del préstamo y a los 192
bytes finales durante este. Las comprobaciones de comandos consecutivos,
barrido parcial, reapertura y ausencia de adquisición pasaron. En caso
de no adquisición el resultado de F1 de la prueba es cero paquetes y
cierre en error.

## Huellas antes del primer control

Se verificaron 117 entradas, incluidos registros, dependencias y el
instrumento de este ciclo. A continuación figuran las fuentes y la imagen directamente
asociadas a BUOY. La cifra tras la imagen es su tamaño en bytes.

~~~text
app_main.c 04110FCCF638E164A237E568859E1392195A93999CDF270E0F1835182C688AD0
dl_rar.c 97CF4BCCE7E08C9C62502CCF067E49F7E249C874D45D8566062792A19A9F4051
buoy.elf 9210DADE61F17DC79B4D9AF50E9D4006E22EFB655D92703599A9F387E9318C68
buoy.bin 5C23F5D0E2B8B6396A47AAAA2BA876D22AF6F9786A5D0F625AD1F3D9515507E4
528032
base_app_main.c B11089DBB3252849438F26CE1F4ACF97C424EEEC7D0AB8BB6C00C52D9238774B
base_dl_rar.c AFEA29225AE81751A0CE697056BFF49116275880C9CA394F4D668D75ED10B2FC
buoy_firmware_test.py 5C82761D318E4D0A9DC3DEAB578EC1411BD769B8A793A0FA93FA60920B8F5BFC
buoy_host.py CF74063FAF7C99339F52BBAF78C4DAA805CA223ECB55D302A98568C89A9920C1
buoy_memory_fw.inc 7A7C7EF34D53AAE602D844F0635BEF33B275167CF6528E719D0FF554C159D2AD
buoy_metrics.py 532C8368738EBAD6C2D58488688E37C0018930CDACAAE711C385BB34E2C9108C
buoy_metrics_test.py FCEFE54C53BDE0E50C543EAE8121E15DC2B75A5DD58C8713D3DF23382D9EB6D8
BUOY_PROTOCOL.md EDACD8D22CB4C134EABB95917F4CBBB1AF1FF52887FF25BB6BD8017196B48F8D
buoy_reader_test.py AC92A04A4C5A68FDF9B4A36E3D9AC076647F0C52F0DD707CF3292E1E05724389
buoy_scope.py 12EB35C77109CD3F9FD50759E762846AB174DAA1EDB017CD02344E02ABE20EC4
buoy_test_commands.inc 3153B634C9BF81EA82C23A92D832812C554371460AFA834702F2631CFFEAC3D6
buoy_test_edges.inc 1035BC511A658F5518C63FD8130DBAC8A4216DE56A6595DCFC93719AB6648CA0
buoy_test_guard.inc 87579A4C840E8494D702BD8F962ACBBDD1811ED699FE4A8D73292F79B851455A
make_buoy.py 16821EF881B16700EC09029DD00D9F51F016E2C29687B21B5239DAC5DF45600A
~~~

## Controles técnicos físicos

Aplicación grabada y comprobada de vuelta en 0x10000 por COM4. Hubo
2/2 controles admitidos, 416/416 Y1, 192/192 C1 y 64/64 F1, con las
ocho pruebas de señal y 32/32 celdas del diseño. Las dos inspecciones
de cada ocasión coincidieron en SF6 vacío. No se usaron estos datos para
decidir la hipótesis de los bloques principales. Los informes con y
sin -O son idénticos, salida 0.

| Control | Tiempo de intento | Válidos A / B de 80 | Asignaciones 11/10/01/00 | Cambios comparables | Δ T11 | Δ L |
|---|---:|---|---|---:|---:|---:|
| 1, modo 2 | 26,89 s | 61 / 78 | 77/1/2/0 | 58 | +0,03350 | −0,03531 |
| 2, modo 3 | 26,73 s | 77 / 79 | 79/1/0/0 | 37 | −0,00150 | −0,00510 |

Las dos sesiones llegaron a la medición. Las pilas mínimas del receptor
fueron de 3840 y 3856 bytes en el conjunto. El trabajador conservó
2240 bytes. Heap inicial de 26336 bytes con bloque mayor de 7680.
El tramo de observación PH8 a PH103 duró 11,399963 y 11,399960 s.

En las comparaciones, las decisiones conjuntas fueron 137/1/20/2.
De 18 recuperaciones con asignación común, T11 mejoró en 17 y L en
16, con ambas favorables en 15. Las diferencias medianas de las
recuperaciones fueron +0,06500 y −0,05725. Las cuatro ausencias de
asignación se dieron sin prefijo detectado. Son cuatro posiciones
distintas con máscara única diferente de la elección inicial.

| Control | Ruta | PH | CFI elegido | Mérito | Margen |
|---|---|---:|---:|---:|---:|
| 1 | A | 50 | 2 | 0,2459 | 0,1895 |
| 1 | B | 88 | 2 | 0,3022 | 0,3025 |
| 1 | A | 90 | 2 | 0,1999 | 0,2877 |
| 2 | B | 94 | 3 | 0,2009 | 0,0531 |

Las 160 comparaciones tuvieron máscara SF5 igual a uno en ambas rutas.
Ningún mérito fue cero ni negativo y no hubo empates. Las 32 identidades
fuera de las comparaciones suman 28 éxitos dobles, tres agotamientos
dobles y una posición sin asignación en ambas rutas. El nuevo registro
no modifica las decisiones de las dos lecturas de inicio idéntico.

## Los tres lotes del 26 de diciembre de 2026

| Archivo | Intervalo UTC | SHA-256 |
|---|---|---|
| buoycheck.json | 11:51:15 a 11:52:25 | 867dddc0aec84085b2882ab98fc521160cf3e67cc7bfbb462633d453165d34f7 |
| buoy_a.json | 11:52:37 a 11:54:31 | 4a37616c299c84e5618fcb8222c1afa3183136bccf34e80a1caba87449d9c4b2 |
| buoy_b.json | 11:54:33 a 11:56:13 | e0e4792ce3c0ed7861f44e01f7a7421b0091b4ccb366fb1dc5236d5f776a47e8 |

En los dos bloques se verificó la aplicación ya instalada sin grabarla
de nuevo. Los tres informes se reprodujeron con y sin -O, salidas
0, 2 y 2 y texto idéntico en cada caso. Los dos bloques pasan a
evaluación conjunta con el archivo B.

~~~powershell
python -B buoy_metrics.py buoy_a.json
python -B buoy_metrics.py buoy_b.json
python -O -B buoy_metrics.py buoy_b.json
~~~

La comprobación de estado posterior a cada lote no mostró sesión activa,
consumo ni eventos nuevos de Monogoto. No hubo intento de conexión.
Los ocho reinicios con resumen completo informaron 26336 bytes de
heap inicial, bloque mayor de 7680 y mínimo de pila del receptor entre
3824 y 3856 bytes. El menor valor del trabajador fue de 2224 bytes.

## Admisión y exclusiones

Las duraciones en segundos, de A1 a A4, fueron 27,09, 26,86, 26,78 y
26,64. En B1 a B4 fueron 20,08, 26,70, 26,04 y 19,50. Se observaron
32/32 sondeos y se guardaron 768/768 C1, 192/256 F1 y 1248/1664 Y1 de
la serie principal. La admisión exige además todas las demás reglas.

* A2 terminó el transporte pero faltó toda doble asignación en las dos
  identidades de fase 2, paridad 0 y orden B primero. En PH44 las dos
  rutas eligieron 3 ante un único candidato 1. En PH92 las dos
  eligieron 1 pero la máscara estaba vacía. Se conserva el veto.
* B1 y B4 terminaron con el mensaje del lector sobre falta de C1 completo
  antes de F1. En ambos se conservaron 96 C1, dos rondas de 48 con
  cabeceras correspondientes, CRC propios correctos y cuerpos iguales
  salvo la versión. El cierre informó dos errores en B1 y tres en B4.
  La calibración PH1 de ambos tiene código técnico 10. En B4 PH8
  tiene además indicadores 0xF6 y estado 10 en ambas rutas. El contador
  de errores del cierre incluye el indicador global. No se interpreta
  como número de bloques fallidos.
* El lector detuvo la aceptación al inicio de F1 porque C1 había
  informado errores. No se conservaron F1 ni Y1 de B1 y B4. No puede
  comprobarse su enlace con Y1 ni ubicar la primera condición interna
  de error a partir del código 10. Tampoco puede inferirse que la
  placa no emitiera el resto por el puerto. Estas dos sesiones no
  tienen barrido Y1 para añadir al historial.

Quedan 1040 Y1, 480 C1, 160 F1, 520 inspecciones de cada subtrama,
20 sondeos, 240 parejas y 80 celdas del diseño en los cinco reinicios
principales admitidos. Se conservan las exclusiones, sin sustitución
ni voto en la comparación.
