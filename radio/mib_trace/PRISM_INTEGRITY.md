# PRISM · Integridad de la comparación y diagnóstico de calibración

[Protocolo](PRISM_PROTOCOL.md) · [Revisión de PCFICH](PRISM_REFERENCE.md) · [Análisis entre reinicios](PRISM_TAILS.md)

## Generación y comprobación previa

Se conservó la cadena de [fuentes de BUOY](BUOY_INTEGRITY.md) y la
[base previa](FOCAL_INTEGRITY.md), AGPL-3.0-or-later. La implementación
añade medidas a la primaria SF5 de difusión pública. El cálculo de la
decisión y las llamadas de decodificación se conservan. El observador
guarda seis bytes por ruta y posición en la región prestada después
de adquirir, con los punteros de la búsqueda ya fuera de uso. La
región mide 1152 bytes. El inicio del heap en los ELF de BUOY y PRISM
es el mismo, 0x3fca2568. El objeto transitorio pasa de 6 a 9 bytes.
La imagen de aplicación final tiene 530816 bytes. Se verificaron
las siete secciones cargadas, la huella del ELF incorporada y la de
la propia imagen. Se comprobó la configuración RX y el conjunto de
símbolos de radio. Esto no sustituye una medición externa de emisiones.

Se conservó por separado la precompilación 30b202c9, sin usarla para
medir. En la versión final se guarda la primera clase de calibración
de cada posición sin sobrescribirla. Las únicas clases utilizadas
son las siguientes.

| Clase | Primer grupo que rechazó esa posición |
|---:|---|
| 1 | Entrada, estado del receptor, máscara inválida, fase o redundancia |
| 2 | Paso temporal o intervalo de la posición |
| 3 | Consistencia de asignación, validación de datos o estado de las medidas |
| 4 | Estado inesperado cuando falta asignación |
| 5 | Selección de formato, máscara SF5 o votos de control |
| 6 | Redundancia, bloque, calidad o comprobación de las dos rutas |
| 7 | Procedencia del espacio de trabajo |
| 9 | Solo se constató un rechazo al revisar el cierre |

La clase 8 queda reservada. El lector coteja posición, ambas copias
de C1, CRC, TWIN_FAULT y cierre fallido antes de informar una clase.
Un paquete C1 sin Y1 no permite verificar ese enlace. El diagnóstico
nunca aporta una lectura al contraste.

## Pruebas del instrumento en PC

* El lector pasó 10 pruebas y el conjunto 13, con y sin optimización
  de Python. La reproducción en memoria de diez reinicios verificó el
  recorrido de captura, control y ambos informes principales. Un
  ensayo negativo adicional con veto de calibración en el primer
  reinicio de A y sin F1 ni Y1 en él mantuvo 3/4 admisiones en A y
  7/8 en total. El diagnóstico conservó PH1, clase 2 y código 10.
* MSVC 32 y 64 bits, con AddressSanitizer y en ambas variantes de
  aritmética, verificó las métricas, límites y protección de la memoria.
  Las cuatro ejecuciones produjeron la misma salida. Se comprobó
  específicamente el caso del menor subnormal binario con DAZ y FTZ.
* Se contrastó la función C de medida frente a una evaluación
  independiente en Python, 4096 vectores por configuración. Se
  detectaron dos falsos ceros con descarte de subnormales y, durante
  la corrección, una doble inversión de signo en la lectura de
  números normales. La versión final dio 4096/4096 en cada uno de
  los cuatro entornos. Los datos de prueba verifican el cálculo,
  no representan una medición de recepción.
* El empaquetado C coincidió con el contrato en 83456 combinaciones,
  55757 válidas y 27699 rechazadas. Se compararon los emisores C1
  y F1 extraídos de la aplicación final en 32 y 64 bits con un
  empaquetador independiente. Por arquitectura fueron 640 paquetes
  en cinco barridos de transporte, tres de control y dos con fallos
  de clase 2 y 9. Se verificaron los cuerpos, versiones, cabeceras,
  CRC y enlaces. Estos contrastes adicionales se ejecutaron desde
  el entorno de revisión, fuera del banco unitario permanente.

## Reproducción local

Con el Python del entorno de ESP-IDF 5.5.3 y MSVC instalados, desde
este directorio. Los comandos de revisión no abren el puerto.

~~~powershell
python -B prism_firmware_test.py $Stage --asan
python -B -m unittest prism_reader_test
python -B prism_metrics.py --self-test
python -B prism_metrics.py prismcheck.json
~~~
~~~powershell
python -B prism_metrics.py prism_a.json
python -B prism_metrics.py prism_b.json
python -B -m unittest pilot_prism_contrasts_test
python -B pilot_prism_contrasts.py prism_b.json
~~~

Repetir cada orden Python con -O para contrastar. El auxiliar de
contrastes pasó cinco pruebas en ambos modos. Se corrigió la lectura
de datos e incidencias del control en el auxiliar antes de contrastar
los resultados. El instrumento y las muestras congeladas permanecieron
intactos. Los tres informes del instrumento coincidieron byte a byte
con y sin optimización. Los de las series y el auxiliar terminan con
código 2 por los vetos. El del control termina con código 0.

| Informe local | Bytes stdout | SHA256 |
|---|---:|---|
| Control | 71344 | caaefa4dc2b6eb4882441d92fe21571e4f665cfcb8b2be940318dc1403c403f4 |
| A | 100453 | 3cb488fd1279af8d927dd06b77c48ee5fa8fecb03df2abe713449e0883a27bee |
| A y B | 172628 | 8a19d56e9cc25c59442410977511e0dc0d5223c83e0cc8e35f8b56f00f83dad9 |
| Auxiliar | 33568 | 30119c78dd1815a95bfe2917e5b969fded2ed5d43a5d6a3fcf71ebe159358b3f |

## Ensayos en la placa

En COM4, aplicación en 0x10000, verificada por lectura tras grabar.
Dos controles técnicos, ocho intentos principales y ninguna reposición.
Se respetó el orden de modos e inversiones del [protocolo](PRISM_PROTOCOL.md).
La consulta de eventos tras cada bloque devolvió cero eventos, sin
sesión de datos y cero bytes. El firmware escucha difusión pública.
Las funciones de transmisión y el registro de abonado quedan fuera.

Los dos controles pasaron. De 160 comparaciones resultaron 113/160
aceptaciones de A y 149/160 de B, con 36 solo de B. Hubo 18/32
identidades aceptadas en cada ruta. Sin incorporar estos resultados a
las series. El conjunto principal conservó cuatro de ocho reinicios.

| Serie | Y1 | C1 | F1 | Motivo del veto |
|---|---:|---:|---:|---|
| A1 | 0 | 96 | 0 | C1 err 2. PH13 con códigos 10 en ambas rutas y máscara SF5 múltiple |
| B1 | 0 | 96 | 0 | C1 err 3. PH5 clase 2 y PH8 con ambos códigos 10 |
| B2 | 208 | 96 | 32 | Contadores MASK de formato inválido |
| B4 | 0 | 96 | 0 | C1 err 3. PH7 clase 2 y PH8 con ambos códigos 10 |

En A1 las dos copias de PH13 registran 3 en las dos máscaras SF5,
con dos bits de candidato. En la ruta B se indica formato 1. La
máscara múltiple basta para incumplir la condición de confianza
cuando hay asignación. El registro no revela el orden interno de
todos los rechazos en esa posición. No hubo clase de calibración.
En B1 y B4, la clase 2 concuerda en ambas copias, con estado 10. Si
se alteró el salto temporal o su intervalo, el dato compacto no
distingue cuál de ellos. El código 10 de PH8 no tiene clase propia.
No se atribuye ese segundo veto a la causa del primero.

En los tres casos se recibieron las dos rondas completas de C1 con
CRC y copias concordantes. Al cerrar C1 con errores, el lector detuvo
la incorporación de F1 y Y1. No puede verificar el enlace hacia Y1.
La falta de Y1 guardado no prueba pérdida de paquetes en el cable.

En B2 se verificaron por separado CRC, copias y enlaces de C1, F1 e
Y1. El observador registró una línea de 1375 bytes ASCII con 183
signos de igualdad. El formato previsto de MASK contiene 73 campos,
1 + 32 + 40. La línea original no se guardó. No se identifica el
origen de esa diferencia ni se reconstruye el resumen. Se mantiene
la exclusión y se reserva el barrido completo contra reutilización.

En los cuatro reinicios principales admitidos, el menor valor reportado
de pila de inicio fue 3824 y el mínimo de la otra lectura de pila
fue 2224. Heap inicial 26336 y bloque mayor 7680. Se verificaron
los 103 pasos y 590 unidades de la rejilla temporal por reinicio.
Ninguno de estos contadores evalúa la potencia de la señal.

## Archivos locales

Huellas de la imagen, fuentes generadas, base restaurada, instrumentos y
registros agregados. Las tres salvas de fábrica, recepción conjunta y
recuperación conservaron sus huellas. MicroCore sin cambios.

~~~text
app_main.c 0FD4C9CAC4786BF9A870A7E116400861CDEB5B4509E36DD9297E52BEBA0E32F8
dl_rar.c FFFB2588CDC089580AEF46F7673F2316A137D47254EDA3141ABB0D36E2ECF684
prism.elf BBDDC666DD613C26A1D4E88397977FC3359663E18555ABE68F01B691605BE510
prism.bin 22B3896E5109A9F37070A412678672E4132636089091E85B5BBC2CE575DE98DD
base_app_main.c B11089DBB3252849438F26CE1F4ACF97C424EEEC7D0AB8BB6C00C52D9238774B
base_dl_rar.c AFEA29225AE81751A0CE697056BFF49116275880C9CA394F4D668D75ED10B2FC
make_prism.py 841CDEFD4D9489E1AEF601115871863F448C1CB9DE3039CE69D702EB18884E93
PRISM_BASELINE.md F64FA86B8905D0B1B76EDFE0A47DB1244B8957925665336BF31ADD6D81FBFE87
prism_firmware_test.py F7750EE4E442905EDEC68A70CAB8B99662B0170B452599B734B6C4CB5EBF63B5
prism_host.py 16E479FCB105CD49585E87BB00782606196F4392F0CEEFCCAC12DC3FF6883BAE
prism_memory_fw.inc F34D74AB4C095A92BC72C6A8FED93A8D3765479A7D197A1DA47A761E1F67C1BA
prism_metrics.py ED945ED085984A1F16C2DD9EB0DB6E1EFDEB178AF5669A52B885C361630ED2D4
prism_metrics_test.py F206D88B6417FD0CFC46F9EF1C19BA40DB3031C8C7B92E2B11D6304A915B4BAB
prism_phy_fw.inc B2C97D44CF8B4025258A19495C995159F62393AE4E7C1AADD0B6940B82F8AF78
PRISM_PROTOCOL.md 976F9C610309328D46DD3195E63C0B0F7371D14948B4DB6A46A481E166FCEFD5
prism_reader_test.py 60F0B76D189FAC3EE430A80478AAC4E7DB13E6EDEE2CBB90BBEA22D980818E06
PRISM_REFERENCE.md 720ED9BB0BAA329D712B580629DF3BB91EB984F626569B40B28A58BC65819763
prism_scope.py 2F3F14A43DAC43C68E6A5DC3253C2C379F60179AF7072866226F78D222CA8CAA
PRISM_TAILS.md 7D3E113258553602E47A46A77C7F367FD0253E75ACCD7B284DAD59EAAA9B1C93
prism_test_edges.inc BE9C9B61DA76271119ADF29C32B9ADB958024246A42B020DDE5A209527702DCA
prism_test_metrics.inc AE91A8D763DD09BA1C55CC7AD9812117FDB998B866C3992828A5A4F20ABDE5ED
prism_types_fw.inc 34CE481A092DFAA7DA30535EFCF3F96CAB285628EE5CFCFFFD23DB501A39B595
prism_wire.py 25754B0B99EF7332FA921AE9F0DBAE928B606B34733538654DC06D8BF674D91E
prism_wire_fw.inc 79BAD9C915F07DC8BA03D975E3F284272FD1B9C71A33DC7266E9E5A7EB9C22F5
prismcheck.json AA1708562782D8158E3E7F16360891B56DD2BB6438CD4D74C6A4304D3D40C45F
prism_a.json 576813E06AF64E459A70B5B0F34CC487B621B70ABDF5A66FE862D9F0FCA91EAD
prism_b.json D04701E69A962BCC6EA22A5D176A5F2485D940AEE8437D8A55D912551CFD871C
pilot_prism_contrasts.py 203954258E5C022E6DE4B308FFFADA0B8AE2BEEA2382AFE17E305BD76C863C85
pilot_prism_contrasts_test.py 3013F8E8987C90CE381285F272D0172A17FBBA424C7B8E9F8DE987D9BCC0CA72
~~~


## Revisión independiente D

Sol reprodujo los resultados por lectura independiente en memoria
de los paquetes de la placa, sin usar el resumen como fuente. Confirmó
los denominadores, las cuatro exclusiones, las medianas por ruta y
los signos en pares de igual geometría. Verificó la imagen frente al
ELF, incluido el segmento de datos dividido, la configuración de
recepción y el tamaño del espacio prestado. Comprobó 13 pruebas y
la reserva previa de 103/53. Contrastó las medidas del auxiliar
con su propia lectura. T01, T23, D0, D1 y D11 se calcularon además
por separado y coincidieron entre las dos revisiones. La observación
nueva se limita a la rama FOCAL_GRID sin modificar el criterio de
selección. Instrumento PASS técnico. Continuidad FAIL con 4/8. La
lectura de la referencia srsRAN no constituye un ensayo de su método
sobre la placa.
