# TIDE · Integridad y reproducción local

[Protocolo](TIDE_PROTOCOL.md) · [Contrato de campos](COAST_WIRE.md) · [Imagen](COAST_INTEGRITY.md)

Se preservó sin recompilar ni grabar la imagen de COAST en el ESP32-S3.
La verificación de la aplicación se realizó sobre la flash en 0x10000.
Mismo ajuste temporal y de frecuencia que COAST y dos inicios sobre
cada captura. Se conservaron sus 67 huellas de control y se fijaron
otras 33 para este contraste, con solapamiento entre ambas listas. El
protocolo, los cinco archivos nuevos y sus huellas anteriores a la
medición son los siguientes.

~~~text
tide_host.py E72511A37BA2AE4F75FC6B79A9868A0543B2FC6EE11065E7CADBD9B2AC174179
tide_metrics.py EED0CE34859729F6849C615C3EB5BAEE382F9E92326DC94BE7A5CA9B10129C0E
tide_metrics_test.py 958D55EE11A82804E7121E7BA413C77BCEEE247F500124C8D29BF6BDF7151307
TIDE_PROTOCOL.md 3874DE0B036319F89E06440AB2369D021323F8F043249ED04FEC1C9B185C1CCE
tide_reader_test.py 70425978297F59DFBCBC6561C1D18E8AD3E2744663A765CA8BF51912EE84AD94
tide_scope.py D54A4C3288AF7A5461FB6E70392D956343CE7893C89DA0B2E397E6337ACF7B06
~~~

El observador está limitado al Reader de cada reinicio. Envuelve su
método ligado durante la lectura y lo restaura incluso ante fallo.
No modifica el criterio de admisión. Al recibir una línea que produce
la excepción de incompatibilidad, registra una categoría y la etapa
sin almacenar su contenido ni huella. No explica retrospectivamente
el fallo del segundo control de COAST. Se conservaron los dos intentos
anteriores y se reprodujo el histórico de 85 prefijos y 35 barridos.

Se verificaron las 14 pruebas del lector y ocho del informe en Python
normal y optimizado. Las pruebas de PC en memoria no son observaciones
de campo. Incluyen el rechazo original, la privacidad del diagnóstico,
los cortes de línea, el histórico incompleto, los prefijos reutilizados,
ambas configuraciones de orden, las decisiones y la separación de
calendario, efectos y calidad.

Desde la carpeta de este archivo con Python de ESP-IDF y pyserial.
Los siguientes comandos releen los informes sin abrir el puerto.

~~~powershell
python -B -m unittest tide_reader_test
python -B tide_metrics.py --self-test
python -B tide_metrics.py tidecheck.json
~~~

Se debe obtener el mismo estado y la misma salida de los informes
de campo con -O. El código de retorno resume la integridad. La
dirección y la magnitud son decisiones separadas.

~~~powershell
python -B tide_metrics.py tide_b.json
python -O -B tide_metrics.py tide_b.json
~~~

Ambas ejecuciones terminan en 2 por el veto de B1. Las huellas se
refieren a los archivos completos con su final de línea original.
Se midió el 26 de diciembre de 2026, en hora UTC, por COM4. Se verificó
la aplicación antes de cada lote sin escribir la flash.

| Registro | Intervalo UTC | SHA-256 |
|---|---|---|
| tidecheck.json | 11:14:28 a 11:15:25 | 5334ef118fa4f4e61b63b1cd4e7234539cf164b8892aff8f6f33b80e58589fd9 |
| tide_a.json | 11:15:35 a 11:17:26 | 345ac24b079e4e67b7616c69fe860f8135dd08dc4109d0058e8a3327afd2be21 |
| tide_b.json | 11:17:29 a 11:19:19 | ea7fd432eb9ff60df395f7be6d158a456aaf269b5c906dde296a02ee0614aace |

Los diez reinicios finalizaron el transporte sin incidente de lectura.
Los 95 prefijos y 45 barridos reservan también el reinicio rechazado.
Sol D reconstruyó las rondas, comprobó CRC, enlaces, geometría, órdenes,
intervalos, las decisiones de identidad y las condiciones de exclusión.
El estado del proveedor se consultó después de cada lote. Sin eventos
nuevos ni sesión activa y sin consumo observado. El receptor solo lee
difusión pública. No intentó establecer sesión de datos.

## Controles físicos separados de los bloques principales

Los dos reinicios pasaron, uno por modo. Hubo 416/416 Y1, 192/192
C1, 8/8 sondeos, 208 inspecciones por subtrama, 32 celdas del
diseño cubiertas y 206 intervalos de rejilla verificados. Las
duraciones de PH8 a PH103 fueron de 11,399953 y 11,399952 segundos.
La precondición de 2/2 se comprobó antes de abrir la primera serie.
En los controles se observaron 32 identidades programadas, 30 con
doble asignación y aceptación, dos sin asignación en ambas rutas
(PH44 y PH45 del primer reinicio). Se separan de las comparaciones.

| Control | Aciertos A / B de 80 | Cambios efectivos | Doble geometría en los cambios | T11 mejora | L mejora | Δ T11 | Δ L |
|---|---|---:|---:|---:|---:|---:|---:|
| 1, fases 0 y 4 | 79 / 80 | 35 | 34 | 20 | 26 | +0,01310 | −0,01065 |
| 2, fases 2 y 6 | 80 / 80 | 19 | 19 | 11 | 13 | +0,00170 | −0,01468 |
| Total | 159 / 160 | 54 | 53 | 31 | 39 | +0,00700 | −0,01234 |

Se aplicó el antecedente 61 veces, incluidas siete con corrección
cero. Hubo 99 detecciones en las 160 comparaciones. T11 y L mejoraron
a la vez en 24 de los 53 cambios con calidad comparable. La única
aceptación adicional fue en PH28 del primer reinicio, fase 0, con
−5 muestras y seis intervalos desde el último prefijo. La máscara
SF5 tenía un candidato en ambas, pero solo B obtuvo asignación y
decodificó con estructura válida en dos iteraciones. Esa diferencia
no admite un contraste de calidad sobre los dos brazos. Los demás
159 casos fueron aciertos dobles. Estos resultados son de los
controles y no dan votos al ensayo principal.
