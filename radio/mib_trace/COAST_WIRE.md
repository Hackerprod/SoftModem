# COAST · Acuerdo de implementación del contraste

Astra A propuso el ensayo, Sol B aprobó con aislamiento y controles
explícitos. La base de generación es PACED congelado. Sin modificar
históricos ni los staging. Dentro de COAST se denomina A al inicio
original, B al que conserva la última corrección firmada del prefijo
en ausencia de una detección. Ambas rutas usan exclusivamente W después
de la calibración. La calibración PH0–7 permanece intacta. Las dos
rutas comparten b.words, CFO aplicado, fase, origen y duración, cambian
solo el inicio. Usar span_masks y dual_on=1 en ambas.

## Inicio y programación

Para i en 8..103, t=i−8, j=t//2, h=t%2. B primero si (j%4 in {1,2})
XOR inv XOR h. Identidad programada si j%6==0, entonces el mismo inicio
que A en B. Antecedente es la existencia de un lock real anterior
desde PH8 en el mismo reinicio, incluido si aquel delta firmado fue
cero. No usar calibración ni decisión para inicializarlo. Actualizar el
antecedente después de usar el de i−1 en cada posición, incluso en
identidades y sin asignación, solo si hubo detección real de A.

A = nominal + cp firmado original. Si no hay lock, cp debe ser cero.
Nominal = (8×offset + 62)//125. B = nominal + último delta real si no
hay lock actual, hay antecedente y no hay identidad programada.
En los demás casos B = A. El uso de un delta cero cuenta como aplicación
pero no como cambio de inicio. Requerir 0..364 en ambos sin recortar.
No realimentar el reloj ni FOLLOW con B. Y1 conserva A y las mediciones
reales de prefijo, incluso para las filas en que se aplica B. Quedan
prohibidas las sumas JOIN a partir de PH8. Cambiar el orden nunca
cambia los índices lógicos A y B ni el plan del peso. La calibración
y el calendario son MIDPOINT y PACED, siete intervalos de dos pasos y
96 de seis, sin reajustar la rejilla. Solo recepción de SI pública.

## C1, sin muestras ni contenido de mensajes

Dos rondas como T1, C1, C1END count=48 err=0, luego Y1 de ambas rondas
e Y1END count=104 err=0. Conservar las cuatro demoras de PACED tras
los intentos y cierres, sin reintentos. C1 codificación base64 canónica
de 72 bytes, todo little endian. Clave de fila del JSON coast con
packets, count, err. Los 8 primeros bytes como en T1, versión 3 y 131,
pareja, modo, inversión y CRC32 de enlace a Y1 sin cambios. Los dos
bloques de 28 bytes siguientes, de t=2j y 2j+1, tienen formato <10H8B.

| Campo | Contenido |
|---|---|
| 0..19, diez uint16 | inicio B, K B, T01 B, T23 B, T11 B, D0 B, D1 B, D11 B, recortes W de A, recortes W de B |
| 20..27, ocho uint8 | rb B, nr B, cfi B, rv B, fase B, máscaras de A, máscaras de B, indicadores |
| Máscaras por ruta | SF5 en nibble bajo, SF6 alto |
| Indicadores bits 0 a 3 | B primero, identidad programada, prefijo B válido, conservación aplicada incluso delta cero |
| Indicadores bits 4 a 7 | comparación de bytes hecha, bytes iguales, fallo técnico, UPER B |
| 64 | byte de recorte de calibración correspondiente o cero, como T1 |
| 65,66 | una por posición. Estado de A en nibble bajo, B en nibble alto |
| 67 | estado de calibración en nibble bajo como T1. Bits 4 y 5 marcan uso de SOLO_ARENA de t par e impar. Bits 6 y 7 reservados cero |
| 68..71 | CRC32 del cuerpo 0..67 como T1 |

Por posición, marcar arena si al menos un brazo empleó SOLO_ARENA.
Si se usaron los dos, exigir misma clase de reserva. Si ninguno tiene
asignación, bit cero. Verificar en placa en orden de ejecución real que
no se regresa de propia a temporal. Conservar los dos códigos por
posición. 0 sin asignación, 1..8 CRC, prefijo y UPER estrictos con
número de iteración, 9 agotamiento sin CRC, 10 error técnico. Otros
inválidos. Sin asignación B se mantienen fase B esperada, inicio y orden.
RV B = 255. K, rb, nr, cfi, T, D, recortes, prefijo y aceptación de B
cero en dicho caso. Mantener la máscara real sin imputar asignación. Sin asignación A, conservar ausencia original en
Y1 y recortes A cero. Las ausencias no se reutilizan en calidad.

En cada ruta comprobar RC CFI=0, longitud no negativa, SF6=0, SF5 sin
bit 8 y para asignación exactamente 1<<(CFI−1) con confianza y votos
CFI crudo y normalizado nulos o coincidentes. Sin asignación registrar
la máscara SF5 real sin exigir cero. Contradicción de máscara con una
asignación es veto técnico. Comprobar
fase, RV, geometría, K, capacidad, origen, número de componentes por
mitad y contadores. Verificar todas las condiciones anteriores de
twin_source, gain_valid, TWIN, MIDPOINT y PACED que correspondan al
mismo brazo. En todo inicio idéntico, incluso si fallan, exigir votos de CFI crudos y escalados, máscaras,
asignación, geometría, métricas, recortes, códigos y resultados iguales.
Comparar K/8 bytes completos con CRC cuando haya inicio idéntico con
asignación o dos aceptaciones. Exigir entonces comparación y coincidencia,
en los demás casos ambos indicadores cero. Comparación no exporta
contenido. Cuando las asignaciones sean diferentes en inicios diferentes
conservar sus resultados de calendario y declarar discrepancias. No
sumar calidad a doble asignación con geometría distinta. Nunca aceptar
dos payloads discrepantes. Todos los errores técnicos se retienen
hasta el cierre con err, se marcan por fila y vetan el reinicio.

## Aislamiento

Reutilizar filas de trabajo y join_soft solo según el contrato. Fijar
GAIN_PLAN a W en ambas posiciones de diagnóstico y verificar en ambas
la igualdad de dematch de la copia interna W antes del único turbo de
cada ruta. Este control interno de cada ruta se distingue de la
identidad programada entre rutas. No se necesita solo_decode secundario.
Validar las métricas originales de cada ruta antes de guardar la compacta.
No modificar dl_rar.c salvo necesidad justificada y validada.

Mantener intactos los totales de A. Con B no registrar nada en L0/L1
de A, usar window_slot=0. Trabajar en la misma reserva activa, sin
reiniciarla. Sin enviar el resultado B a inspect_si global. Verificar
sib1_cell y probe_parse con relleno además de la decisión de CRC.
Conservar y restaurar campos activos y contadores, incluidos phase, join,
gain, quality, smooth, epoch, late, cfo, window_slot, unscaled, si_used_cfi,
si_used_rv y dual_on. sched_save/restore cubre gap, cost y public_grants
únicamente. Preservar contadores originales de span_stats, reuse_rows,
dual_submit/join/busy/stack y fallback. Antes de restaurar exigir en B
n=ok=clear=1, put=get=3, err=bad=cmp=orig=0, save/load/wipe positivos,
RUSE en SF5 y SF6 con calls=active=1, want2=used2>0 y want3=used3>0,
sin fail/diff/bad, bins=llr=0, used2 y used3 como máximo 144, dos trabajos terminados, sin fallback, sin trabajador
pendiente ni scratch_stats.err. Ninguna limpieza debe silenciar un error.
Descartar temporales antes de continuar. La reserva persistente si_decoder de B no puede cambiar la clase
que recibe A sin veto. Controlar identidad de origen con calibración,
no liberar el decodificador persistente. FULL/HYP siguen siendo solo de
A. En B se exige por posición CRC, prefijo, UPER con relleno y acuerdo de
contenido con A cuando procede. No declarar HYP independiente de B.
Las mediciones B se contabilizan
mediante sus registros independientes, sin alterar el significado de
los totales primarios de 104. El control de identidades y rigurosidad
del cierre sigue vigente aun con errores de una sola ruta.
