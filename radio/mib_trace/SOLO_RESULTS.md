# SOLO · Control técnico de la segunda lectura aislada

[Plan](SOLO_PROTOCOL.md) · [Antecedentes de calidad](SOLO_HISTORY.md)

**FAIL técnico en los dos reinicios.** No se abrieron los bloques
principales. Ninguna suma permite determinar si perjudicó a la
segunda oportunidad. El registro no se sustituye ni se incorpora a
los contrastes de una versión posterior.

## Qué llegó de la placa

Se cargó únicamente la versión 2/130, de 510.944 bytes, después de
validar las siete secciones de carga del ELF y el resumen del fichero.
La comprobación posterior en la memoria de la placa coincidió con la
imagen escrita. Los dos reinicios en orden 23 produjeron 104 posiciones
cada uno. El receptor se limitó a difusión pública de forma pasiva.
Monogoto indicó cero eventos y ninguna sesión de datos en la ventana.

| Modo | Y1 recibidos | SO1 recibidos | Sumas previstas | Controles sin suma disponibles | Rechazos del observador |
|---|---:|---:|---:|---:|---:|
| 2 | 208 | 16 | 21 | 6 | 27 |
| 3 | 208 | 16 | 5 | 11 | 16 |
| Ambos | 416 | 32 | 26 | 17 | 43 |

Se confirmó en las dos copias el código de error 138 (0x8A) con
duración sin informar en las 43 posiciones donde se esperaba una
comparación. Las otras 53 quedaron sin sonda, como se había previsto.
El enlace entre cada grupo y los cuerpos de sus doce filas Y1 fue
correcto, también los CRC individuales y el orden. Un error del
observador imposibilita la comparación. Las 43 observaciones no se
clasifican como 00 ni como ningún resultado del decodificador.

## Lectura parcial del receptor primario

Son datos descriptivos de los controles invalidados. La auditoría
estricta acredita 0/2 sesiones de SOLO.

| Modo | Primeras válidas / fallo con asignación | Ausencias en primeras | T11 de válidas / fallidas | D11 de válidas / fallidas | Parejas con acierto | Racha máxima | Intervalos en plazo |
|---|---:|---:|---|---|---:|---:|---:|
| 2 | 19 / 23 | 6 | 0,5988 / 0,4899 | 0,3336 / 0,4292 | 32/48 | 11 | 94/95 |
| 3 | 43 / 5 | 0 | 0,5369 / 0,5596 | 0,3368 / 0,4119 | 48/48 | 1 | 95/95 |

Medianas de las primeras fiables únicamente. El segundo reinicio
volvió a mostrar pilotos T11 más coherentes en los fallos junto con
D11 mayor. Las lecturas totales postcalibración fueron 46/96 y 87/96.
El primer reinicio incluye un intervalo con un ciclo de exceso en
PH63 y una racha de once pérdidas. Todos los intervalos dieron dos
pasos. La comparación válida de primera contra segunda sigue pendiente.

## Diagnóstico de memoria

El bloque libre máximo en el instante de la medición inicial fue de
7.680 bytes en ambos reinicios, de 26.352 bytes libres en total. En
el ELF, la llamada a aligned_alloc del decodificador SI pide 9.152
bytes (0x23C0) alineados a 16. El decodificador primario admite otra
reserva desde la memoria temporal liberada tras el demapeo. La función
solo_decode rechaza la falta del bloque contiguo antes de intentar
decodificar. Los trabajadores sí registraron 208 envíos y 208 uniones
en cada reinicio y ninguna ocupación conflictiva.

La diferencia constituye una explicación comprobable. El máximo libre
inicial precede a las peticiones y no hay un indicador que separe cada
motivo del rechazo 138. Se necesita medir la procedencia efectiva de
ambas reservas, sin reutilizar un puntero que ya haya perdido vigencia.

## Procedencia y verificación

Las fuentes generadas derivan de CONFIRMHOLD. El decodificador turbo
genérico local de srsRAN conserva su licencia AGPL-3.0-or-later. La
ruta de [sch.c](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/phch/sch.c#L391-L405)
y la acumulación en [rm_turbo.c](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/fec/turbo/rm_turbo.c#L386-L420)
se consultaron como referencia funcional. La suma saturada en
sib_pair_llr procede del código del proyecto. El segundo pase,
los controles y el formato SO1 son propios de este ensayo.

En PC pasaron 13 pruebas del lector en modo normal y optimizado, 729
patrones de cambios de calidad y las alteraciones del registro. Luna
comparó en PC 399.000 componentes, 912 casos del turbo y 672 casos
integrados. El banco de PC dispone de una reserva principal para la
comparación normal y verificó el rechazo si esa reserva falta. No
reproduce la disponibilidad real de memoria del microcontrolador.

| Elemento | SHA-256 |
|---|---|
| SOLO_PROTOCOL.md | `81DCDC6FE059324D495B89FE2BEF5D4566E755816D6A18276F1F6CD0B7948EE9` |
| app_main.c | `A92703617043816EF50BA1D1DD1EB088DE5F03A4123E72AEB95880036074C8D9` |
| dl_rar.c | `6239CC9BAB17A8038EB4EAC1FD1F2B96ED1DED672C744446D4434E7DFFDA6E62` |
| solo.elf | `BEE14E4C321931217D24D93821AB2521289B2E4F7A7858B6DB80492332AE4107` |
| solo.bin | `8C441FC18D68028BF53BF49677F06124F913ABF84F61BC56E21D00F83254A397` |
| solocheck.json | `09EB3FE90E071C9F7D8151A9D7D7503589978194376E06830B375A35699EE1BA` |

~~~powershell
python -B solo_metrics.py --self-test
python -B solo_quality.py --self-test
python -B solo_metrics.py solocheck.json
~~~

La tercera orden debe devolver 2 por los errores del observador.


## Dictamen D

Sol verificó independientemente los 416 Y1, 32 SO1, sus enlaces y CRC,
las 208 inspecciones de cada subtrama y ocho sondeos. Se confirmaron
43 rechazos en 43 comparaciones solicitadas. La primera sesión cubrió
12/12 bloques fijos y 85/89 móviles. La racha de once fue PH90–100.
En la segunda se cubrieron las 89 ventanas. Los 42 intervalos con
antecedente solicitado estuvieron en plazo. La solicitud en PH103 del
primer reinicio carece de sucesor. El exceso PH62 a PH63 siguió a
una primera lectura. **FAIL técnico y contraste indeterminado**.

[SPAN](SPAN_RESULTS.md) ya había documentado la falta de esa reserva
en las 192 inspecciones. [RESERVE](RESERVE_RESULTS.md) documenta el
fallo de arranque al añadir una reserva estática adicional. Conservar
la memoria temporal existente permite investigar esta vía sin
volver a introducir esa reserva.
