# ANGLE · Qué explica el giro residual de los pilotos

[Plan previo](ANGLE_PROTOCOL.md) · [Resultados históricos](ANGLE_HISTORY.md) · [Comparación anterior](PILOT_CHANGES.md)

## Control fuera del contraste principal

En los dos reinicios de control en el ESP32-S3 se verificaron
416/416 Y1, 192/192 AG1, 208 inspecciones de cada subtrama y ocho
sondeos. Las 192 oportunidades posteriores a la calibración dieron
186 asignaciones fiables, 166 mensajes aceptados y seis posiciones
sin asignación. Las 96 parejas dieron al menos un acierto, 87 de
ellas al primer intento. Hubo ocho rescates por combinación y uno
con solo la segunda lectura disponible. Las dos rachas máximas fueron
de dos posiciones. Los 206 intervalos tuvieron dos pasos positivos,
los 190 interiores quedaron en plazo y las 24 ventanas fijas y
178 móviles incluyeron algún mensaje válido. **Control técnico PASS.**
No se usaron sus indicadores en el contraste de calidad.

## Qué se midió

El receptor mantuvo el estimador temporal de CONFIRMHOLD y el mismo
criterio estricto de aceptación de información pública SIB1. El ángulo
residual se observó sobre los mismos pilotos utilizados para evaluar el
canal. No se usó para cambiar el giro, ajustar ganancias ni escoger un
resultado. La asignación, la aceptación, la dispersión y las dos
componentes de cada correlación quedaron enlazadas por posición y por
ronda. Los registros no contienen mensajes ni muestras de radio.

En los datos se conserva la magnitud T y se agregan las componentes
real P e imaginaria Q. P penaliza las referencias desalineadas en fase
y combina el ángulo con la magnitud. D11 mide la dispersión de las
magnitudes reales e imaginarias de los símbolos ecualizados en el tramo
final. Una D menor es favorable. La dirección de los datos y el valor
correcto de cada símbolo quedan fuera de esa medida. No es EVM.

El modo 2 usa fases 0 y 4 y el modo 3 usa fases 2 y 6. Fase y versión
de redundancia varían juntas. Los intervalos de 40 ms se comprueban
en el reloj de la placa. Un reinicio aporta 3,8 s entre el primer y el
último turno del tramo posterior a la calibración. Los reinicios se
informan por separado y no representan una sesión larga ininterrumpida.

## Serie principal y oportunidades perdidas

**Integridad 7/8. Repetibilidad de la proyección sin determinar.
Recepción sostenida no aprobada.** Los dos bloques se realizaron con
la misma imagen. Hubo un veto técnico B4 y una sesión A3 con una racha
de 11 lecturas sin aceptación. No se sustituyó ninguna. Las 336
parejas verificadas de las 384 previstas aportan 327 con al menos un
mensaje válido. Las nueve parejas fallidas están en A3. Los 48 casos
de B4 quedan sin acreditar. Las 672 oportunidades verificadas dieron
659 asignaciones fiables, 13 ausencias y 583 aceptaciones.

| Reinicio | Modo | Fiables 1ª / 2ª | Éxitos 1ª / 2ª | Sumas válidas / hechas | Parejas /48 | Racha | Fijas /12 | Móviles /89 | Plazo /95 |
|---|---:|---|---|---|---:|---:|---:|---:|---:|
| A1 | 2 | 47 / 46 | 42 / 44 | 5 / 5 | 48 | 2 | 12 | 89 | 95 |
| A2 | 3 | 48 / 48 | 48 / 47 | 0 / 0 | 48 | 1 | 12 | 89 | 95 |
| A3 | 2 | 47 / 45 | 25 / 30 | 14 / 19 | 39 | 11 | 11 | 85 | 95 |
| A4 | 3 | 47 / 47 | 47 / 45 | 0 / 0 | 48 | 1 | 12 | 89 | 95 |
| B1 | 2 | 46 / 46 | 40 / 42 | 6 / 6 | 48 | 2 | 12 | 89 | 95 |
| B2 | 3 | 48 / 48 | 40 / 46 | 8 / 8 | 48 | 1 | 12 | 89 | 95 |
| B3 | 2 | 48 / 48 | 44 / 43 | 4 / 4 | 48 | 2 | 12 | 89 | 95 |
| B4 | 3 | Veto PROBE | — | — | — | — | — | — | — |

B4 envió los registros, pero el segundo sondeo dio alt de 367559,
por encima del límite previo que exige menos de 250000. Se conserva
el veto y la reserva del barrido. El bloque A acredita 832 Y1, 384 AG1
y 416 inspecciones por subtrama. El B acredita 624 Y1, 288 AG1 y 312
inspecciones por subtrama. En total 28 sondeos acreditados de 32.
Hubo 380/380 y 285/380 intervalos interiores verificados a tiempo,
con 95 sin admitir. Los 49 intervalos de calibración y siete de
entrada en B de las sesiones verificadas fueron de dos pasos. En el
calendario completo se acreditaron 721/824 pasos positivos de dos.
Aprobadas en continuidad y cadencia seis sesiones de ocho previstas.

## Entre sesiones de la misma fase y del mismo bloque

Seis sesiones dieron 48/48 parejas y una presentó huecos. Solo A1 y
A3 son una comparación de ambos resultados en el mismo bloque y modo.
En las otras tres combinaciones de bloque y modo faltó al menos uno
de los resultados. Medianas en las primeras fiables, incluidas las
rechazadas. Las escalas T, P y D emplean diezmilésimas.

| Sesión | Parejas | Primeras fiables | T01 | T23 | T11 | D0 | D1 | D11 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A1 | 48 | 47 | 6035 | 6739 | 6071 | 3633 | 3451 | 3330 |
| A3 | 39 | 47 | 4301 | 6123 | 5533 | 3982 | 3799 | 3768 |

Las tres coherencias son superiores y las tres dispersiones inferiores
en A1. Para las seis sesiones completas juntas, la mediana de las
medianas T11 fue 6090,5 y D11 fue 3414,5. Una única sesión con huecos
limita la interpretación. Por eso se examinan también las lecturas
fallidas dentro de cada sesión.

## Dentro de cada sesión

En 331 primeras fiables hubo 286 aciertos y 45 fallos. T11B mediana
6073 y 5581, P11B 5831,5 y 4951, D11B 3455,5 y 3986. D0B fue
3680,5 y 4270, D1B 3454,5 y 3982 respectivamente. Estas medianas
agrupan primeras fiables. La decisión predefinida usa los cruces
estratificados de la tabla siguiente con ponderación por sesión.

| Sesión | Estratos mixtos | Primeras comparables | Cruces | T11B | P11B | D11B inversa | Diferencia P−T exacta |
|---|---:|---:|---:|---:|---:|---:|---|
| A1 | 2 | 47 | 102 | 0,80057 | 0,76761 | 0,68807 | −29/880 |
| A2 | 0 | 0 | 0 | — | — | — | — |
| A3 | 2 | 47 | 272 | 0,51429 | 0,56515 | 0,85016 | 47/924 |
| A4 | 0 | 0 | 0 | — | — | — | — |
| B1 | 2 | 46 | 120 | 0,81875 | 0,93125 | 0,79063 | 9/80 |
| B2 | 2 | 48 | 158 | 0,66449 | 0,63801 | 0,72281 | −317/11970 |
| B3 | 2 | 48 | 88 | 0,23864 | 0,43182 | 0,84091 | 17/88 |
| B4 | — | — | — | — | — | — | — |

Las 95 primeras fiables de A2 y A4 fueron todas válidas. Se incluyen
en la cobertura y carecen de fallos contra los que comparar. Hay solo
5/8 reinicios y 10/14 estratos admitidos con ambos resultados. Los
191 aciertos y 45 fallos comparables producen 740 cruces dependientes.
Media disponible por reinicio T 0,60735, P 0,66677 y D inversa 0,77851.
La diferencia exacta de P menos T es 78241/1316700. No es una ganancia
en recepción. P corrige el orden de T en 57 cruces y lo invierte en 19.
En los 367 desacuerdos estrictos de T con D, corrige 50 e invierte cinco.

En A la diferencia disponible fue +0,00896 en modo 2 sin contraste
en modo 3. En B fue +0,15284 y −0,02648. Solo tres reinicios
favorecieron a P y dos favorecieron a T. El resultado del criterio
principal queda sin determinar. La media de las sesiones disponibles
no habilita una selección ni un cambio del estimador.

## Límites de una corrección común de fase

En A1 frente a A3, las medianas de P01, P23 y P11 fueron 5860 frente
a 4137, 6471 frente a 5588 y 5905 frente a 4943. En las cinco sesiones
con ambas clases, al comparar las medianas entre lecturas aceptadas y
fallidas de cada reinicio, P11B favoreció el acierto en cuatro, T11B
en tres y D11B en cinco.

En s11 la proporción retrospectiva del desajuste de pilotos normalizados
que se podría suprimir con un giro común perfecto se obtiene como la
suma de T menos P sobre la suma de 10000 menos P según
[la identidad anterior](ANGLE_HISTORY.md). En las 286 primeras aceptadas
dio 75799/1221378, el 6,21 %. En las 45 fallidas dio 27361/232778,
el 11,75 %. Ningún caso de P mayor que T. En modo 2 las proporciones
fueron 5,00 % y 13,08 %, en modo 3 fueron 7,55 % y 4,59 %. En este
último solo hubo ocho primeras fiables fallidas.

En un cruce exploratorio posterior se proyectó Z11B girado por el
conjugado del fasor unitario de Z01B. El valor real subiría en 148
de 331 primeras, sin empate. Cambio medio de −33,82 en diezmilésimas.
En las primeras válidas subió en 127/286 con media de −69,11. En
las fallidas subió en 21/45 con media de +190,48 y mediana de −2,86.
El indicador no respalda propagar automáticamente el ángulo observado
en s7 hasta s11. Es álgebra sobre referencias físicas guardadas.
Se desconoce cómo habría cambiado la decodificación.

## La racha de A3

Se examinaron retrospectivamente los once turnos consecutivos sin
aceptación y once a cada lado. En cada tramo hay diez asignaciones
fiables. Medianas sobre ellas, ángulo absoluto en milirradianes.

| PH | Aciertos | Sumas | T11B | P11B | Ángulo | D0B | D1B | D11B | Parte de giro |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 69–79 | 3 | 3 | 4432,5 | 4195,5 | 165,61 | 4195,5 | 3738 | 3712,5 | 3,64 % |
| 80–90 | 0 | 4 | 4690,5 | 2410 | 776,52 | 4377,5 | 4269 | 4180 | 26,01 % |
| 91–101 | 6 | 3 | 5094 | 4916,5 | 262,39 | 3958 | 3803 | 3941 | 6,68 % |

En el centro hay seis primeras y cuatro segundas fiables, frente
a cinco de cada clase a ambos lados. Paridades 7/3, 7/3 y 3/7.
Solo en las primeras P11B pasa de 4244 a 3488 y a 5594. D11B
pasa de 3758 a 4036,5 y a 3976. El ángulo absoluto sube de 93,92 a
672,63 y luego baja a 184,71 mrad. El calendario de A3 contiene los
95 intervalos interiores en plazo. Hubo cuatro sumas dentro de la
racha, una oportunidad sin asignación y diez rechazos con asignación.
Este ejemplo indica que la magnitud de los pilotos puede mantenerse
mientras cambia la dirección y empeora la dispersión. No se puede
inferir la causa física de ese cambio.

## Otros desgloses

Con las tres dispersiones menores en B que en A se aceptaron 224
primeras de 243 y se recuperaron 239 parejas. Con las tres mayores
fueron 10 de 17 y 15 parejas. De las 17 hubo ocho en que mejoraban
las tres magnitudes T y solo tres aciertos iniciales en esas ocho.
Los datos proceden de mediciones A/B simultáneas de calidad, con
decisión exclusiva del estimador temporal B.

| Zonas con D mayor | Total | Inicial | Pareja | Suben las tres T | Inicial en ese grupo |
|---|---:|---:|---:|---:|---:|
| 0 | 243 | 224 | 239 | 161 | 148 |
| 1 | 44 | 31 | 43 | 27 | 21 |
| 2 | 27 | 21 | 26 | 15 | 10 |
| 3 | 17 | 10 | 15 | 8 | 3 |
| Empate | 0 | — | — | — | — |

Las 328 segundas fiables se dividen en 286 sin suma con 260 aciertos
y 42 con suma con 37 aciertos. Entre las últimas, la mediana de D11B
antes de sumar fue de 3796 en las 37 aceptadas y de 4284 en las cinco
fallidas. La de P11B fue 5338 y 2158 respectivamente. Las cinco sumas
fallidas pertenecen a A3.

| Bloque y modo | Turnos por paridad | Primeras fiables 0 / 1 | Aciertos iniciales 0 / 1 | Parejas 0 / 1 |
|---|---:|---|---|---|
| A modo 2 | 48 | 47 / 47 | 36 / 31 | 44 / 43 |
| A modo 3 | 48 | 48 / 47 | 48 / 47 | 48 / 48 |
| B modo 2 | 48 | 46 / 48 | 42 / 42 | 48 / 48 |
| B modo 3 | 24 | 24 / 24 | 19 / 21 | 24 / 24 |

El total de parejas dio 164 frente a 163 de 168 por paridad. No se
reproduce en ambos bloques el sentido de los aciertos iniciales por
fase del histórico. La agrupación no justifica una preferencia de
paridad.

## Origen y controles

Generador local AGPL desde DUAL y CONFIRMHOLD con los mismos
acumuladores complejos y el turbo de la rama de recepción de NoModem.
En esta fase no se ha copiado un nuevo algoritmo externo. Se amplió la
telemetría con los seis productos ya disponibles. La reserva en g_x1 es
de 7.968 bytes, quedan 224. Los ángulos se inspeccionan después del
barrido para no incorporar funciones trigonométricas al cálculo de los
nuevos indicadores durante la captura.

Se verificaron 18 pruebas del lector y 13 de análisis con y sin
optimización de Python, 27 de regresión de lectores previos y 25
rechazos del generador. El control aritmético adicional en memoria
coincidió en los 60 ensayos, 120 estratos y 8.640 cruces. El banco
de transferencia en MSVC de 32 y 64 bits contrastó 14 ejecuciones por
imagen, 2.900 Y1 idénticos y 768 paquetes AG1 por arquitectura. La
verificación adicional con AddressSanitizer pasó. Estas pruebas usan
datos de software y solo verifican la instrumentación.

Durante el control, Luna añadió pruebas de interoperabilidad y una
opción de AddressSanitizer en los archivos de PC angle_test_transfer.inc
y angle_firmware_test.py. El primer lanzamiento principal detectó el
cambio de huella y se detuvo antes de abrir el puerto. Se comprobó que
el protocolo, el lector y la fuente e imagen del receptor permanecían
idénticos, se volvió a validar el control guardado y se repitieron
las pruebas antes de abrir el bloque A. No se sustituyeron mediciones.

Se verificaron las siete secciones de carga del ELF y la imagen en la
placa. El control usó la escritura de la aplicación. Los dos bloques
principales solo requirieron verificar esa misma aplicación y reiniciar.

| Artefacto | SHA-256 |
|---|---|
| app_main.c | `278F10A653DA4665603227E5CCE3692F312D3C9BA40D0AEBCB4FD709ECBF17F0` |
| dl_rar.c | `13ED87951EDF26A05379DD7EECC49BC5CA7944AE56F5B0B34712A965D7A0337A` |
| angle.elf | `8126EED79D41C32F3B1854EC3F5530EAF2E7F43F19B3FCE810710B0719B944FE` |
| angle.bin | `039671DBE8B761519AC5B4A9ED9B4D820AB62B38006FE5942CFE2E21A58227EB` |
| anglecheck.json | `863729572BAA41585CCE75173BEF984C67D7D2C2F4B2050209DFD62C72F69F7E` |
| angle_a.json | `22CA4210C3B029E3E039386A955791A89982FF71952BD57B8BA46738180114BB` |
| angle_b.json | `B35D3CD0D38B685ADE63D54CE61119510840E9B37C06823B4DEFFE4E5F51BBB4` |

Las consultas de eventos a Monogoto cubrieron 08:44:40–08:45:21,
08:47:12–08:48:09 y 08:48:11–08:49:09 UTC del 26 de diciembre de
2026. Cero eventos, sin sesión de datos. El ensayo mide exclusivamente
recepción pasiva de señales de difusión pública. No usa credenciales
celulares ni intenta transmitir o registrarse.

## Reproducción

~~~text
python -B angle_firmware_test.py $Stage --asan
python -B angle_metrics.py --self-test
python -B angle_quality.py --self-test
python -B angle_metrics.py anglecheck.json
python -B angle_metrics.py angle_a.json
python -B angle_metrics.py angle_b.json
python -B angle_quality.py angle_a.json angle_b.json
~~~

Las tres últimas órdenes terminan en 2. El programa de calidad mantiene
la visibilidad de los datos válidos y el veto de B4. Sol D regeneró
las tablas desde Y1 y AG1 de manera independiente, verificó el signo
y el enlace con el ELF y corroboró los denominadores históricos, los
cruces y las fracciones del giro. Los 68 prefijos de 96 y los 18
barridos de 104 son distintos. El conjunto incluye el barrido vetado.
