# Protocolo de diagnostico PBCH

Dos reinicios AB (0) y BA (+40 kHz) con 366 citas por brazo de CENTER_PROTOCOL. Sin seleccionar sesiones. Si falla la adquisicion, conservar el intento y permitir un reintento exploratorio por ajuste perdido. Solo difusion publica pasiva. Conservar contadores, sin IQ ni identificadores.

Medida principal sobre B dinamico con SSS aceptada y ambas posiciones en rango. Contar intentos, errores internos, rechazos, CRC devuelto, validez y confirmacion por rama. Medir huecos incluso sin SSS. A fijo es control de perdida de ventana. Evaluar discrepancias inicio directo y predicho en las mismas capturas. Separar perdida de referencia, fallo de decodificacion y rechazo por coherencia entre observaciones.

En B comparar medianas de energia y coherencia CRS central, calidad CP y coherencia maxima de repeticiones antes del Viterbi, en exito y fallo del decodificador inicial. Comparar solo dentro de la misma ruta, con FSTD condicionado al fallo del primer modo. Contrastar ademas con los vecinos validos mas cercanos de la misma fase relativa, antes y despues, si existen. No extrapolar si faltan fallos sostenidos. No hay referencia externa del canal ni verdad terreno para el MIB.

Contraste CP por validez en pares 1/4 y 2/8 con igual inicio e igual captura. Primario CP ok original, exploratorio todo finito. La historia de confirmacion mezcla calidades. Contar 2/8 global y con SSS. No cambiar umbrales. No adoptar una correccion si no gana en ambas sesiones primarias. Repetir cobertura nominal en 180 intervalos tras 4 citas y cierre, con conteos desde frio. Informar cualquier coste de ejecucion en las capturas.

## Segundo control exploratorio tras reproducir la perdida

Dos veces AB con desplazamiento 0, primera tras 120 s de RTS activo, segunda inmediata. Verificar silencio y reinicio, sin inferir temperatura. Misma posicion proyectada para cuatro ramas de cada brazo. F residual fijo, P instantanea PSS, M mediana de las ultimas cinco estimaciones aceptadas, D residual mas M menos primera mediana. Calcular M y D solo con referencia actual y ventana llena, sin realimentar el seguimiento. Metrica principal validez en cuartetos comunes, desglosada por sesion, primeras y ultimas 60 citas. Informar cobertura y cierre de todas. Comprobar si el cambio de frecuencia por si solo recupera las mismas capturas y si la repeticion cae en ambas parejas. No atribuir temperatura ni adoptar cambios por una sola sesion.

## Control final acotado

Una nueva sesion AB tras 120 s de RTS solicitado. No se garantiza reset sostenido ni temperatura. Sustituir D por H=(F+M)/2. Sobre B con SSS aceptada, cuatro intentos y M >= +2450 Hz antes de redondear, comparar validez 8 vs 1 y separadamente vs 2 y 4. El limite se eligio a partir de los resultados previos, no es umbral de recepcion. R4 solo secundaria en pares que llegaron a esa etapa. Si no hay casos elegibles, no evaluable. Confirmaciones pueden tener historia anterior. Sin barrido de parametros.
