# FOCAL · Procedencia y verificación del instrumento

[Plan anterior a la toma](FOCAL_PROTOCOL.md) · [Contrato](FOCAL_WIRE.md)

## Imagen

Generación de app_main.c y dl_rar.c a partir de la cadena verificada
de COAST, a su vez derivada de [la base de recepción](README.md)
de NoModem en la revisión 961c3ac1c07193c6ed492eb3cc1704ffa9005651.
Cabeceras previas de srsRAN en cc8f48a78464c4f1ac70201073279296caa827fd,
como se documenta en [FULL](FULL_RESULTS.md). Los cambios FOCAL son
instrumentación local del selector ya presente. La consulta de la
otra revisión de srsRAN consignada en el protocolo no añadió código
de ese proyecto. Se conserva AGPL-3.0-or-later.

El binario de aplicación de 527.888 bytes se comparó contra el ELF de
ESP-IDF. Las siete secciones asignadas con contenido coincidieron,
incluida la huella del ELF insertada en el descriptor. Se verificó la
configuración de compilación limitada a recepción, la exclusión de
transmisión, el conjunto de símbolos de radio y la ausencia de los
símbolos asociados al DAC y arranque de WiFi comprobados por el proceso.
Se verificaron los archivos restaurados del directorio de compilación.
No se escribió MicroCore ni la copia del GPS.

La tabla estática nueva ocupa 960 bytes. El inicio del heap pasó de
0x3FCA2558 a 0x3FCA2928, diferencia de 976 bytes incluyendo alineación
y estado. El informe final acumula 32 enlaces de 32 bits en la pila,
fuera de las capturas. La tarea receptora conserva 16.384 bytes de
pila y sigue activo el control de desbordamiento. Antes de este ensayo
TIDE informó, en sus siete reinicios admitidos, un mínimo de 3872
bytes de pila del receptor, 2240 del trabajador, 26352 de heap inicial
y un bloque contiguo de 7680. Se comprueban también los controles
físicos antes de admitir los bloques principales.

## Reproducción local

Con el entorno de ESP-IDF y la carpeta local rxpair ya preparada,
ejecutar desde la carpeta de este documento. Las comprobaciones del
instrumento en PC quedan fuera de los denominadores físicos.

~~~powershell
python -B focal_firmware_test.py $Stage --asan
python -B -m unittest focal_reader_test
python -B focal_metrics.py --self-test
python -O -B -m unittest focal_reader_test
python -O -B focal_metrics.py --self-test
python -B focal_metrics.py focalcheck.json
~~~

Con Python normal y optimizado, las 19 pruebas de lector y las 13 del
informe pasaron en ambos modos. Se reprodujeron los 95 prefijos y 45
barridos del histórico reservado. En el banco del instrumento se
contrastaron las decisiones antes y después del observador para 4913
entradas de control. Se probaron extremos de cuantización, empates
exactos y no finitos. En la prueba de desbordamiento de la observación,
el receptor descarta el CFI de una fila inválida. Al cierre se detecta
también la contradicción con la asignación de esa fila. Se corrigió el
recuento esperado de esa prueba antes de medir. La imagen permaneció
idéntica.

MSVC en 32 y 64 bits, incluido AddressSanitizer, dio los mismos paquetes.
Cada uno de los tres programas de 64 barridos de prueba comprobó 1920
F1, 5736 C1, 13288 Y1 y 1984 esperas del canal F1. El nominal aceptó
los 16 casos previstos y vetó los otros 48. Tanto en el ensayo de
escritura corta como al inyectar daños de F1 se vetaron los 64.
Ningún dato de estas comprobaciones se combina con los de la placa.

## Huellas anteriores al primer control físico

La cifra debajo de la imagen es su tamaño en bytes. Los archivos
base son los dos archivos de trabajo tras restaurarlos. Los de prueba
están separados de la imagen de campo.

~~~text
app_main.c C0831849970E2F6ECB6CE00D3D8E27476EE242121A1405380D4E5172F0AB10EF
dl_rar.c 97CF4BCCE7E08C9C62502CCF067E49F7E249C874D45D8566062792A19A9F4051
focal.elf 1C7C71487275E2E61F397389DEC68D6BEA534DD1FB53FCA803798F9DA9B93916
focal.bin B475A8DBA814A14B58703BD4479F835AEB7F20EF096A869F41AEB28BB71049FD
527888
base_app_main.c B11089DBB3252849438F26CE1F4ACF97C424EEEC7D0AB8BB6C00C52D9238774B
base_dl_rar.c AFEA29225AE81751A0CE697056BFF49116275880C9CA394F4D668D75ED10B2FC
focal_firmware_test.py 94DAA4E04464DE0C2F685849B20325D5E26BF55F9FFA7FA3F7365A664D775A3D
focal_host.py 15AD27BB7B34919AF0CD6866342BBCA4525DEE20AC9BD430EA7C4F15EACCEB1C
focal_memory_fw.inc 499F3154DA248EB4987D79359CE6FDC743E7EA78198C68AC18C49C79999E271C
focal_metrics.py D2164D7119DEBFF9597C392D445AD8C874A1FCFB5C71F126567CF21E46799C4A
focal_metrics_test.py 88875ED04B338E26109805F482F3388E94C33D8CE7E48A7F90506F39DF8B81AC
focal_phy_fw.inc 16128CC5B752A981387710DD63C40B10B2810121BE8CE1F12DAC6A5638CC51BB
FOCAL_PROTOCOL.md 8F086A382B0B7AE7D5EBC7C9F6E9DF3D65FC86B54F65B34DDAE62D3580967384
focal_reader_test.py 1C0485E7A10A599F9FD953B1A59DE9D7E88EA038512CFA5A8B3B02E521279102
focal_scope.py 124C93F6F8ADD6DAEA5812C019E51ACAB70DE199BCC258E0349F23F2C674B871
focal_test_edges.inc 85533DEEE46E8A297B0339805B32240EF024F169A283F333D563AB92A306129D
focal_test_grid.inc 60D272C7708D793CE4F744AFDE6F8A7EC083A9CAF52085FC5822493E6E4E0391
focal_types_fw.inc 54C930025832CB6DF1B37C3FD2BA71A69AB67DAF2D0E9CEB95A9DBF1CA346504
FOCAL_WIRE.md 524AE3EF2BD40480BBA2030074C08A8B90EEB505A7D25ABB3F98D6BC2AE5BDE5
focal_wire.py E8B05771BDBEEC58E8FF485823534889A751AA55C1BE307A1258AA97BBA5483D
focal_wire_fw.inc 0EFCC4070FC7B2BA3DB4C769001051A02DE88D1032DB0432932C5C5DE6B2056B
make_focal.py 118CEA25E6EF38F537A918503B6AAA8463B194AC5A85A5BCA03358EE11025CD9
~~~

## Registro físico

COM4, carga de la aplicación en 0x10000 y verificación por lectura.
Inicio 2026-12-26 11:39:18 UTC y fin 11:39:37 UTC. El resumen de
ambos controles fue idéntico con y sin -O, salida 2. El receptor no
alcanzó el bucle de órdenes. La consulta del proveedor al cierre no
mostró sesión, eventos nuevos ni consumo. Sin intento de conexión.

~~~text
focalcheck.json 9467862A4DC2D8204A84D8D25797226C61A74A710B20E217B4DC4DBA2AB53B46
pss.c 41FAC4AF1CF6C511B5B4EB537DC611886C50769F81C4D2ED3DBEFB3062B91432
~~~
