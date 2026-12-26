# COAST · ¿Mejora la recepción conservar el último ajuste de inicio?

[Protocolo](COAST_PROTOCOL.md) · [Implementación](COAST_WIRE.md) · [Verificación y reproducción](COAST_INTEGRITY.md)

**Control técnico FAIL, 1 de 2 reinicios completos.** No se abrieron
las series A y B. La única sesión completa aceptó todas
las asignaciones después de calibrar. En ella
no hubo decisiones discordantes ni fallos de CRC tras PH7. No se puede
determinar si se recuperan los fallos de PACED.

## Campo, recepción pasiva en ESP32-S3

Imagen verificada en flash. Registro local coastcheck.json con SHA-256
DEACD973DE07A20B2439267AAE75731FD17994A3E9C53E0A5CE1366901B533A2.
Ventana de operación del 26 de diciembre de 2026 de 11:01:13 a 11:01:58 UTC.
La consulta a Monogoto al cierre registró cero eventos, sin sesión de
datos y cero bytes de consumo mensual. No se intentó registro ni emisión.

| Reinicio | Modo | Inversión | Segundos del lector | Sondas | Posiciones | Y1 | C1 | Resultado |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 2 | 0 | 26,79 | 4 | 104 | 208 | 96 | Completo |
| 2 | 3 | 0 | 3,10 | 0 | 0 | 0 | 0 | Paquete incompatible con COAST |

El segundo registro conserva CHECK, orden y plan. El lector llegó a
READY y emitió la orden del modo 3. No hay prueba de que la placa
procesase esa orden. La primera anomalía observable
es una línea que pasó por el lector común y no correspondió a ninguna
etiqueta admitida por CoastRecords. No se guardó texto libre y no hay
sondeos, cierres ni mediciones de ese reinicio. El tiempo incluye el
reinicio y es insuficiente para completar el tramo de 11,4 s. La lógica
de la placa imprime los sondeos después de intentar la recepción. Que
no estén en el registro no indica si llegó a ejecutarlos. Una línea
vacía, una advertencia o un encabezado dañado son posibles. No se
puede elegir una causa con lo observado. El fallo se registra como
falta de datos, sin cargarlo a los pilotos, al CRC ni a la red. El observador de
contadores no registra todos los errores de formato anteriores.

## Resultados del primer control

Las siete asignaciones de calibración agotaron el decodificador y una
posición careció de asignación. En PH8 se registró una corrección de
376 Hz. Cambiaron a la vez el régimen de captura, el peso de canal,
el ajuste de frecuencia y el uso de combinación entre lecturas. No
se puede atribuir el salto posterior a una sola de esas diferencias.

La sesión recorrió los 103 intervalos previstos, 7 de dos pasos y
96 de seis, con 590 pasos en total. Los 5.356 límites acumulados son
compatibles con un reloj común. PH8 y PH103 distaron 11,399954 s.
Hubo detección del prefijo en 73 de esas 96 posiciones. En A el inicio
de las 104 lecturas estuvo en 156..193 y en B en 156..187 después de
calibrar. Se comprobaron las 16 celdas, al menos dos asignaciones
dobles de identidad y nueve de comparación por combinación de fase,
orden y paridad. Las 95 posiciones con asignación del tramo observado
usaron la reserva temporal. Cero recortes en ambas lecturas en
PH8–103. En la calibración se contaron 13 recortes en tres agotamientos.

| Subconjunto | Programadas | Ambas aceptan | Solo A | Solo B | Ninguna | Asignación doble de igual geometría |
|---|---:|---:|---:|---:|---:|---:|
| Identidad programada | 16 | 16 | 0 | 0 | 0 | 16 |
| Comparaciones sin cambio | 59 | 58 | 0 | 0 | 1 | 58 |
| Comparaciones con cambio | 21 | 21 | 0 | 0 | 0 | 21 |
| Comparaciones totales | 80 | 79 | 0 | 0 | 1 | 79 |

PH60, fase 0, tuvo detección y el mismo inicio. No hubo asignación en
ninguna ruta aunque la máscara SF5 indicaba un candidato en ambas.
La máscara sola no acredita la asignación. Las demás comparaciones
tuvieron dos asignaciones iguales. La comparación a 5,76 s dio 40
parejas de calendario por ruta, de 40 aciertos iniciales a 39 finales.
Las 39 parejas con ambas asignaciones mantuvieron la lectura en ambas
rutas. Medianas del cambio tardío menos temprano, T11 +0,08390 en A
y +0,08560 en B, L −0,01292 en ambas. Sin cruces acierto-fallo que
permitan medir separación dentro de la sesión.

## Misma captura, inicios diferentes

En 21/80 comparaciones se conservó efectivamente el último
desplazamiento. Los desplazamientos abarcaron de −20 a +12 muestras
con mediana −1. En las otras 59 se detectó el prefijo. No hubo
aplicación de cero ni hueco sin antecedente en estas 80. Se usa la
mediana de los cambios de cada pareja, que no tiene por qué coincidir
con la resta entre ambas medianas marginales. Mayor T y menor D o L
favorecen a B. L mide dispersión de magnitudes de componentes tras
ecualizar y no equivale a EVM frente a un mensaje conocido.

| Medida | Mediana A | Mediana B | Mediana B−A | Favorece B | Favorece A |
|---|---:|---:|---:|---:|---:|
| T01 | 0,51440 | 0,50160 | +0,00060 | 11 | 10 |
| T23 | 0,71420 | 0,71420 | +0,00560 | 12 | 9 |
| T11 | 0,56610 | 0,58500 | +0,00910 | 14 | 7 |
| D0 | 0,37590 | 0,37150 | −0,00570 | 11 | 10 |
| D1 | 0,34090 | 0,34390 | +0,00070 | 10 | 11 |
| D11 | 0,32450 | 0,32880 | −0,00150 | 11 | 10 |
| L | 0,35079 | 0,35750 | +0,00104 | 10 | 11 |

Mejoraron a la vez T11 y L en 6/21. En ocho mejoró solo T11,
en cuatro solo L y en tres empeoraron ambas. Las 21 tenían CRC y
estructura válidos en ambas rutas. Esto no mide el efecto sobre
las pérdidas observadas en los intervalos largos de PACED.

| Grupo | Cambios | Δ T11 | Δ L | T11 mejora | L mejora |
|---|---:|---:|---:|---:|---:|
| Fase 0, RV0 | 7 | +0,00910 | −0,00665 | 5 | 5 |
| Fase 4, RV3 | 14 | +0,01085 | +0,00476 | 9 | 5 |
| Orden AB | 11 | −0,01400 | −0,00261 | 5 | 7 |
| Orden BA | 10 | +0,01330 | +0,00773 | 9 | 3 |
| Paridad 0 | 13 | +0,00910 | −0,00261 | 9 | 7 |
| Paridad 1 | 8 | +0,01085 | +0,00576 | 5 | 3 |
| Ajuste negativo | 11 | +0,00910 | +0,00549 | 8 | 4 |
| Ajuste positivo | 10 | +0,01215 | −0,00212 | 6 | 6 |
| 1 intervalo | 19 | +0,00420 | +0,00190 | 12 | 9 |
| 2–3 intervalos | 2 | +0,03560 | −0,00475 | 2 | 1 |
| PH8–31 | 4 | +0,03430 | −0,00560 | 4 | 3 |
| PH32–55 | 5 | −0,02180 | −0,00261 | 2 | 3 |
| PH56–79 | 6 | +0,00665 | +0,00396 | 4 | 2 |
| PH80–103 | 6 | +0,00890 | +0,00608 | 4 | 2 |

Los grupos se solapan. En los dos huecos de más de un intervalo el
antecedente distaba exactamente dos. No se observó ningún cambio
con antecedente de antigüedad superior a 240 ms. Las fases 2 y 6 no
aportaron mediciones. No hay base para elegir el método ni afirmar
estabilidad a 40 ms. El tramo de diagnóstico solo cubre 96 de las 286
ocasiones, dejando 190 sin observar en la sesión completa.

## Validación independiente

Sol D reconstruyó desde los bytes de ambas rondas los controles,
los tiempos, la cobertura, la asignación y las diferencias de calidad.
Concuerdan las 48 vinculaciones C1/Y1 y los 5.356 intervalos del
primer reinicio. Verificó el historial y las huellas de los archivos
del instrumento. Primer reinicio PASS. Control conjunto FAIL 1/2.
Repetibilidad y magnitud sin evaluar. Los históricos para el siguiente
contraste incorporan 85 prefijos de 96 y 35 barridos de 104.
