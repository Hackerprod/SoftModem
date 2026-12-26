# Seguimiento MIB con normalización SSS

[Protocolo](TRACK_PROTOCOL.md) · [Diagnóstico previo](SSS_RESULTS.md) · [Firmware de ensayo](track.bin)

## Dictamen

Sol D confirmó la integridad de los registros y el binario. El ensayo no superó el criterio de mejora. No hubo adquisición firme para comparar la continuidad. Esto no establece equivalencia entre las ramas. La causa de la baja adquisición permanece abierta.

El nuevo receptor calcula los dos rankings SSS sobre un único pico y comparte las muestras de la misma captura. La ponderación de adquisición normaliza por subportadora. Las dos decisiones conservan el mínimo 0,4, la razón 1,8 y la verificación de identidad, formato y mitad de trama. Cada una alimenta su propio historial de referencias. Los cuatro historiales de MIB son independientes. Las proyecciones se calculan antes de incorporar la observación actual. Las pruebas fueron de recepción pasiva de difusión pública, sin transmisión, registro celular, SoftSIM ni almacenamiento de muestras o identificadores.

## Placa

|Serie|Reinicios|Ráfagas|Picos PSS del barrido|Adquisiciones firmes|Provisionales|
|---|---:|---:|---:|---:|---:|
|A|6|432|2|0|0|
|B|6|432|0|0|0|
|C, réplica|6|432|1|0|0|
|Alternativa, ajuste 1|3|216|0|0|0|
|Alternativa, ajuste 2|3|216|24|0|1|
|Histórica, ajuste 1|3|216|2|0|0|
|Histórica, ajuste 2|3|216|1|0|0|
|Firmware anterior, original 1|1|72|1|0|0|
|Firmware anterior, original 2|1|72|1|0|0|

No se sustituyeron intentos. En el único seguimiento provisional hubo 24 capturas a intervalos de 11 tramas. De ellas, 15 no ofrecieron un pico elegible y 9 fallaron la decisión secundaria en ambas ramas. Hubo cero intentos de decodificación MIB. Los dos controles de firmware anterior fueron sucesivos, con señal no controlada. El resultado es compatible con una dificultad previa al seguimiento, sin descartar una regresión ni identificar una causa ambiental.

## Análisis retrospectivo separado

Sobre 16 sesiones firmes del diagnóstico anterior se conservaron 384 oportunidades, 333 con pico y 59 lecturas válidas en la rama que decodificaba el pico aun con rechazo SSS. La decisión original habría admitido 13 de esas 59 y la normalizada 40. Ambas admitían 12, solo la original 1, solo la normalizada 28 y ninguna 18. Las ventanas proyectadas en rango pasan de 210 a 324 sobre 384. En 173 casos con ambas proyecciones en rango y pico medido, los errores absolutos medianos fueron 4 y 3 muestras. La mediana de las diferencias emparejadas fue cero. El pico no es un patrón independiente de tiempo. Se proyecta disponibilidad, sin imputar decodificaciones ni confirmaciones. Los registros anteriores carecen de las muestras necesarias para volver a decodificar.

## Reproducción

Usar el entorno y el clon fijado en CHIP_README.md, con rebuild.ps1 y la variante track en un directorio nuevo. test_track.cmd recibe la ruta main de la compilación preparada. Ejecutarlo desde un directorio temporal. Los 36 casos sintéticos de PC coinciden con las métricas previas, con el pico fijado sin probar la búsqueda por FFT. Los autocontroles del nuevo firmware prueban dos predicciones independientes antes de iniciar la radio.

~~~powershell
python -B audit_track.py track_a.json track_b.json track_c.json alt_track.json legacy_track.json
python -B retrospective_track.py
~~~

Las bitácoras de control son alt_track.json, legacy_track.json y baseline_track.json (esta última usa sss.bin). El ejecutable temporal track.bin tiene SHA-256 58B480B2650B9C1CCACD33ECC2F8BB26119B9C9535E63EC42AC840EBF97D1F60. La carga se verificó con esptool en la partición de aplicación. Para repetir el contraste en vivo se necesita recuperar la adquisición firme. Mantener las dos ramas y sus umbrales intactos para repetir el protocolo.

Se restauró MicroCore en la placa con verificación de flash y nueve módulos cargados. Se comprobó la huella original de la salva GPS.
