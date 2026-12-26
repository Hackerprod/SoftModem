# SEVEN · Preparación, trazabilidad y revisión del instrumento

[Resultados](SEVEN_RESULTS.md) · [Criterios anteriores al ensayo](SEVEN_PROTOCOL.md) · [Comparación numérica](SEVEN_QUALITY.md)

## Procedencia y cobertura

Se utilizó la base de recepción pública de [PRISM](PRISM_INTEGRITY.md)
y la cadena de fuentes de [FOCAL](FOCAL_INTEGRITY.md). NoModem en
961c3ac1c07193c6ed492eb3cc1704ffa9005651 es la base heredada.
[El registro de FULL](FULL_RESULTS.md) documenta la procedencia de
cabeceras de srsRAN. La revisión de PCFICH de srsRAN 4G en
9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a, AGPL-3.0-or-later, se
conserva como [referencia de PRISM](PRISM_REFERENCE.md). SEVEN no
incorporó código de esa revisión. La hipótesis local de mezclar las
estimaciones en s7 utiliza el mapa de pilotos documentado en el
[protocolo](SEVEN_PROTOCOL.md).

Astra propuso la comparación. Sol B validó el diseño. Luna implementó
la intervención, el registro y los lectores. El coordinador comprobó
el mapeo, la compilación y el dispositivo. Sol D revisó los archivos
generados y volvió a calcular las decisiones desde los paquetes.

Se conservaron los 495 archivos de la etapa anterior. Se verificaron
110 prefijos de 96 posiciones y 60 barridos de 104 en la reserva
histórica. Se comprobó también que la validación del archivo anterior
usa sus propias versiones de C1, sin heredar las de SEVEN.

## Comprobaciones antes de medir

* En la revisión previa se corrigió el desplazamiento de frecuencia
  relativo del puerto 1 para reutilizar el mapa del puerto 0. El
  testigo de estado se conserva hasta terminar F1. Los dos recorridos
  exigen el mismo inicio y decisiones de control.
* La prueba de cálculo en PC abarcó 22.950 casos de geometría en
  cada combinación de MSVC de 32 y 64 bits, con ASan y dos modos
  de punto flotante. Verificó también omisión, doble aplicación,
  ausencia de asignación, cambio nulo, entradas no finitas y limpieza.
  Se ejecutaron 14 pruebas de lectura e informe, en modo normal y
  con optimización de Python. Se comprobaron 18 conversiones en RAM
  de registros previos para ensayar el lector. Ninguna de esas pruebas
  se cuenta como una medida de radio.
* Se conservó fuera de la placa una compilación previa antes de fijar
  el testigo local FNV-1a. La imagen definitiva de 535.376 bytes se
  compiló con ESP-IDF 5.5.3. Se comprobaron la configuración RX, el
  conjunto de símbolos frente al receptor de partida, la integridad
  de la imagen y las siete secciones del ELF. Se verificó la aplicación
  PRISM previa y también SEVEN tras escribir la partición de aplicación.
  No se modificó MicroCore ni la salva del GPS.
* El cambio solo trata información pública de difusión. No se realizó
  registro, autenticación ni transmisión celular. La revisión de
  configuración y símbolos no constituye una medición externa de
  emisiones. Las métricas no incluyen contenidos de mensajes, símbolos,
  muestras, credenciales, ubicación ni identidad de abonado.

## Huellas SHA-256 al abrir el ensayo

| Elemento | SHA-256 |
|---|---|
| SEVEN_PROTOCOL.md | `142503D2B7CE02CAC89A7A8FC247A9BDF2192204F508E3966FD6D74D17250120` |
| make_seven.py | `8487962D3461C41EEBAF58778E993D7D920EECBB74FB0574EB82B6475BB1B128` |
| app_main.c | `DB2AFC9BB3267446495EBB8326992FF5C64852BE0170149F1B40CB094D75799A` |
| dl_rar.c | `A73E2C5C173D283B832CA76847613AEDBBA7D3C3227F03B0C6EBF0633DE49B0F` |
| seven.elf | `E45DD3D1D14E0DD1ACFE388D3F7105B7020D6BA6FED13D0D0927F372F2E1B0BC` |
| seven.bin | `8C6E23C63BAF400C69E0300B71926E65B17F167C6E9459482CF52621FD827539` |
| seven_metrics.py | `DA4CE0FB52A4034A7B88D4BCFB423C223A515CE381D7CC69278B1F545C73BB99` |
| seven_metrics_test.py | `046B1FF2EC0305B41C38BE15BAE9FE4455D6B1E152C40E79F5271AEAE226CE9D` |
| Registro de ambos controles, conservado localmente | `5C16E50CB2A755E13A62E2F9B9D452421ECAF1DCC2C203EFFD943A8A861114C3` |

## Veto del primer control

La primera sesión conservó dos filas de sondeo válidas y terminó con
`Malformed PROBE counters`. El lector de [contadores](collect_broadcast.py)
distingue una línea sin sintaxis válida de una línea con claves duplicadas
o ausentes. No se conserva el texto que causó el veto. No se puede
determinar si hubo un defecto en el emisor, el transporte o el encuadre.
No se recibió una serie Y1, C1 o F1 verificable de ese control.

Después se reserializaron en RAM los seis diccionarios de sondeo válidos
de los dos controles con sus campos numéricos. El lector de
[registros](collect_dual.py) recibió pares de filas fragmentados en
1, 3, 7, 16, 21, 32, 64, 128 y 2048 bytes con cierre LF y CRLF.
Pasaron los 108 pares. En 36 pruebas negativas, una línea cortada,
un tabulador, un byte no ASCII o la ausencia del último número activaron
el error de sintaxis en los 24 casos. Una clave duplicada o una clave
ausente activaron la otra clase de error en los 12 casos. Son controles
del lector. La fila original no es recuperable a partir de ellos.

## Verificación local

Con las fuentes de partida, el registro privado y los binarios locales,
se puede repetir la validación con estos comandos desde esta carpeta.

~~~powershell
python -B seven_firmware_test.py $Stage --asan
python -B seven_metrics.py --self-test
python -B -O seven_metrics.py --self-test
python -B seven_metrics.py sevencheck.json
~~~

El último comando debe devolver el código 2 por el veto conservado.
Una ejecución correcta de los lectores no sustituye al segundo
control físico necesario.


## Corrección de presentación tras el cierre

La primera presentación sumaba las identidades en la matriz junto
a las comparaciones y rotulaba como seguimiento una división de
asignaciones entre sí mismas. Sol D lo detectó durante la revisión.
Se guardaron ambas fuentes previas. El informe definitivo separa
las poblaciones, declara el seguimiento sin medición independiente,
distingue programados, iniciados y admitidos, y muestra la clase del
veto cuando es conocida. Se conservaron sin cambios la decisión,
el lector de tramas, los datos y el firmware. Se ejecutaron las
18 pruebas de presentación y lectura en modo normal y optimizado.
El resultado del control se mantiene en 1/2.

| Fuente al cierre | SHA-256 |
|---|---|
| seven_metrics.py | `5911972B5918BD37B1D6281E44A34F5330A7E72D61F281A99E9A01BA44A59E35` |
| seven_metrics_test.py | `BF6C5D04D140265880705E42108D1B6BE7EDE664F1524029F1D887A0DF044BBE` |
