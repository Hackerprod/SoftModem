# COAST · Integridad, procedencia y reproducibilidad

[Protocolo anterior a la toma](COAST_PROTOCOL.md) · [Formato](COAST_WIRE.md)

## Procedencia

El generador aplica a las fuentes de DUAL la cadena de transformaciones
de PACED. Solo cambia app_main.c. El archivo del decodificador
dl_rar.c coincide byte a byte con el de PACED. No se introdujo código
de otro proyecto. Los archivos de la recepción derivada conservan
AGPL-3.0-or-later. En la placa se mantiene una sola entrada de radio por
ocasión, el estado de la referencia temporal pertenece a cada reinicio
y la alternativa B no realimenta el reloj. Únicamente información de
difusión pública. El binario de aplicación de 525.696 bytes coincide
en sus siete secciones cargables con el ELF, incluido el campo de
huella insertado en el descriptor. Se verificó la exclusión de
transmisión del proyecto del receptor y la ausencia de los símbolos
de salida DAC comprobados en los ciclos previos. El área de preparación
del compilador volvió a sus huellas originales.

~~~text
app_main.c 5FFED71D9CBA0DA41992E65F51474DDCB7FAB9F01308EFD0706F5AC97D967D8E
dl_rar.c E383DD227741450274D0A85EBB393F0B2D51F5EF7DE57FE4542224FFAEB32BC1
coast.elf 6796CDE7C42238139730FF72C4D4F5954E6B5B7DC37E604C8A8886D00E90A0EB
coast.bin 9F019822C203888895D8042C0ADB9ABF4AB6064F39B391C8D1B3D76915E6FC8A
~~~

Se fijaron 67 archivos antes de abrir el puerto. Huellas de los
19 específicos del ciclo en esta fase, incluidos lectores y protocolos.

~~~text
coast.bin 9F019822C203888895D8042C0ADB9ABF4AB6064F39B391C8D1B3D76915E6FC8A
coast_firmware_test.py E7489B865A9E097DD3BDD1DAFD21C8F88459FC07895B34EFA5C8415DBB8D31A7
coast_host.py 85893BB3D802FE64BEC0AED86D2D73E7FC884C9965C6234793E836F396B2ADBE
coast_metrics.py 7FF97B669D10891A85380B830411F9DB8E34A946F7E745069B741933D52B22DF
coast_pair_fw.inc B14A8098BC7D1E9CD6D19422DB17D268E348C0A93C567FABC36A70FC0CED8112
COAST_PROTOCOL.md 35D5E86F1087CA42CC87F3B67D44EA2F0F6D5699C0E6CA21E9BE5ACFF0A0AD4A
coast_quality.py CE08892886C262817D46406B3408F67CC64C8344CBC9C3A14EDFC8407CEF26E1
coast_quality_test.py 78070E49B1227DCBA32118C42E7DDDB621C372ED546CD6743BF8EE136291B0EE
coast_reader_test.py 7020A47C849F13FCF881EA8135C4F55F79ADCFA5AA6A2E7B28FAA9DB86230BE8
coast_scope.py 6D2070F52EC41E0D83F8FD745BD31512BD3F2AF0FBE5E1D01AB2E7B90743FB15
coast_temporal.py 58510F791C508FDEB0A7FE553FE897B36CB2EBFC03865674A258942C02ACBB7C
coast_temporal_test.py 21A9D401F6A2320DA935CD19EA0517D99F4C9C8AFB064B692DC3EA27236FF1E3
coast_test_fixture.inc 35512504EC5B2FA2542148ED24DC62087A18E24E8F5E64C11904C4177612B056
coast_test_sweep.inc 9C4BD873379E60C120FB740C0E40CDC48F33315ECB7AB6DB7E011DCF11A67DE9
coast_types_fw.inc FA9F9EBC794B001F49E499246EB584426ED4E9B0A9223AE6B58F2ABC0E23EB23
COAST_WIRE.md E590692985ABC4BA055FA3258A3533FB382C2EF784ABB350F9EF87F4D8AEC8A7
coast_wire.py F0A7C30AE70247FD5C7DD1204E7680B7EF52B6CE24A1A1775F2D3D7E4B96C624
coast_wire_fw.inc 4A39E7CFB40EDCF6AD4C6B5B1F2F6E187AA4C88963463C1D7C37D6BEE3C76A53
make_coast.py 7D78F8B9401231C9A20B1373725DB0B7D8CFF58082911901EF3DFEB549B38FBF
~~~

## Pruebas del instrumento en PC

* Lector 21/21, calidad 9/9 y evolución temporal 4/4 con el intérprete
  de ESP-IDF tanto en modo normal como con -O. La salida de un archivo
  vetado se compara con su propio dictamen, sin cambiar la muestra.
* C de 32 y 64 bits con comprobación de memoria por ASan. Por ejecución
  del banco de transferencia, 64 barridos instrumentales, 16 válidos,
  36 vetados y 12 incompletos intencionadamente. Se verificaron 5.736
  C1 y 13.288 Y1. Se probaron límites de inicio, actualización de
  antecedente, las dos rutas y sus recuentos, la clase de reserva,
  igualdad de bytes, vetos, control de identidad y escritura corta.
  El generador y las pruebas usan los mismos campos que el informe
  físico. Los servicios de placa se sustituyen solo en el banco del PC.
* Dematch y turbo se comprueban por separado. Los avisos de conversión
  del banco turbo heredado de PC quedan registrados y no hubo avisos en
  la compilación para el S3. Las pruebas informáticas no cuentan como
  lecturas del receptor ni garantizan la entrega por UART.

~~~text
Transferencia f55e8516219b15ee9b4a1e9b94242ff33032b95afbf9d3ec0cdb795d869225f1
Escritura corta 642072d1fd2bc66d336157381b967ce741e2e124be996debd6f3153e63853ba7
~~~

## Reproducción local sin abrir el puerto

Desde la carpeta de este documento con el intérprete de ESP-IDF.
Los archivos originales del PC siguen en la carpeta de preparación
$Stage. Los controles usan coastcheck.json. Repetir
con -O para contrastar los lectores.

~~~powershell
python -B coast_firmware_test.py $Stage --asan
python -B coast_metrics.py --self-test
python -B coast_quality.py --self-test
python -B coast_temporal.py --self-test
python -B coast_metrics.py coastcheck.json
python -B coast_quality.py coastcheck.json
python -B coast_temporal.py coastcheck.json
~~~

Los votos crudos y escalados de CFI de B, la comprobación del dematch
de W y el origen del decodificador durante la calibración se verifican
en la placa. El registro permite comprobar sus vetos, no rehacer esas
operaciones desde muestras. Las banderas de CRC y estructura de B se
registran junto al estado y la comparación local de bytes. No se
exportan las muestras ni el contenido. Las mediciones reconstruibles
de calidad se conservan con la resolución original de una diezmilésima.
