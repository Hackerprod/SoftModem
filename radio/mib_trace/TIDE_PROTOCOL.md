# TIDE · Fase, referencia de inicio y calidad de la decodificación

[Pregunta física y decisiones previas](COAST_PROTOCOL.md) · [Formato de placa](COAST_WIRE.md) · [Cohorte cerrada](COAST_RESULTS.md) · [Origen del receptor](COAST_INTEGRITY.md)

## Alcance fijado antes de medir

Evaluar si conservar la última corrección temporal durante un hueco
del prefijo cambia la recepción de los pilotos, la dispersión de las
componentes tras ecualizar y el número de SIB1 válidos. Se conservan
**todas** las reglas de COAST. Se trata de una cohorte única, con
controles y decisiones independientes. No se agregan sesiones de la
cohorte anterior. El contraste exige en la misma captura dos lecturas
y, fuera de la calibración, exactamente el mismo método de ponderación
W. Solo varía el inicio cuando corresponde, con orden contrabalanceado
y 16 identidades programadas por sesión.

La diferencia instrumental se limita al lector del PC. No se cambia
ni se vuelve a cargar la imagen. Verificar la flash de aplicación
antes de cada lote, sin reutilizar registros. Solo recepción física
de información pública de difusión en el ESP32-S3. No hay transmisión,
credenciales, registro de red, muestras persistentes, identificadores
de abonados ni contenido de difusión almacenado. Quedan intactos
MicroCore y la salva GPS.

La imagen y el resultado previo se comprueban por SHA-256.

~~~text
coast.bin 9F019822C203888895D8042C0ADB9ABF4AB6064F39B391C8D1B3D76915E6FC8A
coastcheck.json DEACD973DE07A20B2439267AAE75731FD17994A3E9C53E0A5CE1366901B533A2
~~~

Exigir el histórico anterior de 84 prefijos de 96 posiciones y
34 barridos de 104. Comprobar los dos controles cerrados de COAST.
El primero se reserva y no se cuenta aquí. El segundo quedó vetado
tras CHECK y orden, sin sondeos, C1 ni Y1, en 3,10 s. Se exige
conservar ambos, incluyendo ese rechazo. Quedan 85 y 35 registros
históricos del tipo correspondiente antes del primer control TIDE.

## Evidencia de un rechazo de transporte

Un observador local al reinicio deja pasar cada línea sin alterarla ni
omitirla. La capa común separa por LF y elimina un único CR final. La
nueva instrumentación conserva los espacios. Solo ante el rechazo
exacto por paquete incompatible con COAST puede conservar la categoría
de la línea entregada al lector, con exclusión mutua.

* Vacía o formada exclusivamente por espacios de valor 32.
* Con al menos un byte ajeno a ASCII.
* ASCII con control, incluida tabulación o DEL.
* ASCII imprimible restante.

Registrar el tiempo monotónico de entrega con respecto al arranque
del intento y a la entrada al bucle de registros posterior al envío
de la orden, así como los conteos de sondeos, C1 e Y1 disponibles.
No conservar el texto, fragmentos ni huellas del contenido. Relanzar
el mismo fallo. Un registro con diagnóstico nunca aporta votos.
Restaurar el lector local al terminar incluso con error o al cerrar.
No interpretar el instante en que el PC entrega la línea como momento
de recepción en la placa. Si reaparece el fallo se podrá caracterizar
el nuevo episodio. La línea del fallo histórico sigue siendo desconocida.

Probar con el mismo lector en Python normal y optimizado. Corroborar
rechazo sin cambio de etiqueta ni ocultación de fallos, cronología,
histórico, reserva, cobertura, denominadores, paridad y cálculos de
calidad. Las pruebas de software verifican el instrumento y quedan
fuera de los resultados de campo.

## Secuencia sin reposición

1. Dos controles en tidecheck.json, modos 23 e inversiones 00.
   Requerir 2/2 íntegros con todas las reglas de COAST. Si falla
   uno, terminar tras esos dos y describir por separado únicamente
   los registros admitidos. No sustituir controles.
2. Con 2/2 abrir tide_a.json, modos 2323 e inversiones 0011.
3. Con el mismo requisito de control abrir tide_b.json, modos 2323
   e inversiones 1100, cualquiera que sea el saldo o los vetos de A.
   Los controles nunca se suman a los ocho reinicios de las series.

La unidad de decisión es el reinicio. Decidir la repetibilidad y la
magnitud por separado exclusivamente con 8/8 íntegros. Exigir el
mismo signo estricto del saldo en al menos 5/8 sesiones y en ambos
bloques, ambos modos, sus cuatro cruces, ambos órdenes y las cuatro
fases. Magnitud absoluta de al menos 67/640. Registrar los resultados
11/10/01/00 en orden A y B y el saldo 01 menos 10. Reportar 640
comparaciones de calendario y 128 identidades aparte. Si hay un
veto, las mediciones admitidas son descriptivas. Contabilizar cada
intento y sus ausencias, incluso si falló antes de observar una señal.

## Calidad y fase

Separar asignación, agotamiento del decodificador y aceptación
estricta por ruta. Clasificar cada sesión por ruta en sin asignaciones,
sin agotamiento o con al menos un agotamiento en las 80 posiciones.
Declarar aparte cuántas asignaciones se perdieron y si hubo 80/80.
Comparar aciertos y agotamientos en estratos comunes de fase y RV,
orden, paridad y geometría de las dos asignaciones. Mantener las
medianas y las puntuaciones de separación de COAST_PROTOCOL sin
imputar valores en pérdidas de asignación. Ante falta de cruces
comparables declarar el resultado indeterminado.

Conservar por posición T01, T23 y T11 de pilotos y D0, D1 y D11 de
componentes antes del peso. Para L usar (n0 D0 + n1 D1)/(n0 + n1)
en fracciones exactas antes de redondear. No se dispone de símbolos
transmitidos conocidos para comparar la EVM. Mostrar los cambios B−A
sobre geometría igual y cambio efectivo de inicio, incluidos los
fallidos. Distinguir por signo, edad del antecedente, orden, paridad,
fase, decisión, reinicio, cuarto y en las 40 parejas i e i+48 por
sesión tras retirar las identidades. Mostrar además la primera pérdida
observada y su recuperación o censura, y la última ocasión por ruta.
Distinguir el calendario de las 80 comparaciones del tramo completo
de 96 con identidades.

En modo 2, 40 posiciones de fase 0 con RV0 y 40 de fase 4 con RV3.
En modo 3, 40 de fase 2 con RV2 y 40 de fase 6 con RV1. Contrastar
4−0 o 6−2 dentro de sesión, con paridad y orden comunes cuando
existan. La fase y RV están ligadas. En cada bloque comparar S3−S1
y S4−S2 sin escoger la dirección retrospectivamente. Usar el mismo
peso por estrato común de Reading.key y promediar las diferencias de
medianas entre sesiones, indicando cobertura. Los resultados proceden
de observaciones temporalmente dependientes. Son 96/286 ocasiones
separadas por 40 ms en el periodo de diagnóstico, muestreadas cada
120 ms. No se modifica el requisito de 40 ms ni se afirma continuidad.

Astra A definió el contraste. Sol B aprobó el diagnóstico local y
los criterios sin relajar el veto. Los análisis se contrastan de modo
independiente con los paquetes íntegros de las dos rondas.

## Desglose exploratorio por el rango observado en COAST

Una vez conocido el único control histórico admitido y antes de abrir
TIDE se comparó el intervalo −20..+12 de cambios de inicio observados
en aquel control con los siete reinicios admitidos de PACED. Aquí se
incluyen los huecos de las 80 comparaciones con antecedente, incluso
cuando vale cero. Las 16 identidades por sesión se dejan aparte. En
PACED se usaron tanto las identidades como las detecciones sin
asignación para actualizar la referencia, siempre desde PH8.

| Último desplazamiento, muestras | Calendario | Asignadas | Fallos W | T11 mediano | L mediana | Fallos W en asignadas de edad 1–2 |
|---|---:|---:|---:|---:|---:|---:|
| Inferior a −20 | 116 | 104 | 78 | 0,4577 | 0,4461 | 30/50 |
| −20 a +12 inclusive | 206 | 202 | 4 | 0,6045 | 0,3624 | 1/102 |
| Superior a +12 | 16 | 16 | 1 | 0,5373 | 0,3813 | 0/9 |

En el primer grupo los 78 fallos se reparten entre A3, B1, B2 y B4
con 30, 21, 16 y 11 respectivamente. El rango se deriva de un control
previo y puede reflejar también qué sesiones y momentos se comparan.
Mostrar las mismas franjas en TIDE por separado, tanto en asignaciones
como en calidad donde exista doble geometría igual. No se usan para
excluir ni elegir un rango operativo. Estos cortes no se incorporan al
receptor ni a sus criterios de aprobación.
