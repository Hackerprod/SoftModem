# FOCAL · Decisión de formato de control y calidad después de ecualizar

[Motivo](TIDE_RESULTS.md) · [Campos y validación](FOCAL_WIRE.md) · [Reglas heredadas](TIDE_PROTOCOL.md)

## Pregunta fijada antes de medir

En 20 de 560 posiciones de TIDE hubo un candidato público en el
barrido completo pero faltó al menos una asignación primaria. La
implementación evalúa tres formatos por dos caminos. En el primero
usa la mejor de tres correlaciones de PCFICH para elegir la extensión
de control y busca la asignación SI solo en ella. En el segundo
examina las tres extensiones y registra el conjunto que superó las
comprobaciones de control de SI. Ambos caminos comparten el
decodificador de asignaciones. La ausencia de un voto en el control
auxiliar esp_sdr_cfi4 no equivale a la ausencia de decisión primaria.
En las sesiones admitidas de TIDE el par de votos auxiliares se abstuvo
728/728 veces en A, incluyendo la calibración.

Astra A propuso observar la decisión primaria antes de que se pierda y
Sol B aprobó el protocolo en el dominio de recepción estrictamente
pasiva de difusión pública. El ensayo usa el ESP32-S3, sin credenciales
ni tráfico privado. No se registran contenido, muestras de radio,
ubicación, identificadores de personas o datos de la celda. Ninguna
transmisión, selección forzada, conexión, sustitución de la primaria
o cambio de umbral. No se tocan MicroCore ni la salva del GPS.

## Cobertura y exclusiones

* Nueva imagen FOCAL generada de COAST. Dos controles físicos en
  focalcheck, modos 23 e inversiones 00. Se exigen dos íntegros
  antes de abrir ambos bloques en el orden siguiente.
* focal_a, cuatro intentos con modos 2323 e inversiones 0011.
  focal_b, cuatro con modos 2323 e inversiones 1100, independiente
  del rendimiento de A. Ningún reemplazo. Confirmar la imagen en
  flash antes de cada lote. Verificar la reserva inicial de 95
  prefijos y 45 barridos incluyendo TIDE completo y su veto.
* Mantener los requisitos de integridad anteriores, las cuatro
  comprobaciones de señal, geometría, calendario, cobertura doble
  por celda, orden, paridad, cierre del informe y estados. Exigir los
  208 Y1, 96 C1, 32 F1 y sus dos rondas vinculadas por reinicio.
  Rechazar el reinicio si falta cualquier lectura instrumentada,
  el formato medido no coincide con el usado en una asignación, hay
  discrepancias para inicios iguales o incumple el contrato.
* Mantener separadas las ocho calibraciones, las 16 identidades
  programadas y las 80 comparaciones por intento. Fases 0 y 4 en
  modo 2, 2 y 6 en modo 3. Desde PH8 ambas rutas usan la misma W.
  A se ajusta con la detección de prefijo, B conserva la última
  corrección desde PH8 durante huecos fuera de las identidades. No
  cambia el calendario. Se muestrean 96/286 posiciones en 11,4 s.
  Los 190 huecos de cada sesión quedan sin observar.

## Decisiones

1. Desglosar cada ausencia primaria por ruta y por sesión según la
   máscara SF5 vacía, múltiple, única coincidente o única discrepante
   con el CFI intentado. SF6 debe permanecer vacío. Contabilizar por
   separado las posiciones afectadas y los reinicios. Un solo caso
   con candidato único coincidente descarta que todas las ausencias
   con candidato único observadas se expliquen por discrepancia de
   selección. Sin ausencias con candidato único, resultado indeterminado.
2. Solo 8/8 sesiones admitidas y una o más ausencias discrepantes
   con candidato único en al menos dos reinicios principales distintos
   justifican un contraste físico posterior con esa hipótesis. Se
   mantienen los vetos aunque la dirección sea favorable. No contar
   controles técnicos, identidades o repeticiones del mismo reinicio.
   Nunca declarar un bloque recuperado por el solo hecho de ser
   candidato. No se pretende atribuir el CFI transmitido con certeza.
3. Por sesión y ruta, comparar mérito, margen, empates y CFI por
   aceptación estricta, agotamiento y ausencia. Describir asociaciones
   dentro de sesión y si cambian con la fase, orden y detección de
   prefijo. No fijar un corte de mérito ni excluir observaciones por
   su desenlace. Las comparaciones sobre la misma ocasión o reinicio
   comparten muestras y no se consideran independientes.
4. En las asignaciones comparar la coherencia de los pilotos T01,
   T23 y T11 y las dispersiones D0, D1, D11 y L entre aciertos y
   agotamientos de geometría compatible. Entre rutas, comparar
   cambios en T11 y L en la misma ocasión con inicio diferente y
   geometría común. Separar la falta de asignación del agotamiento.
   No estimar EVM desde magnitudes sin referencia. Documentar
   sesiones sin cobertura de alguno de estos resultados.
5. Repetir la auditoría desde paquetes por un camino independiente
   de los lectores de campo. Sol D contrasta integridad, máscaras,
   decisiones y alcance. Una serie incompleta solo aporta resultados
   descriptivos. Ningún resultado de este ciclo equivale a recepción
   continua a 40 ms ni a una conexión de datos.

## Contrastes de calidad decididos antes de abrir FOCAL

En TIDE los 23 agotamientos de A y el de B estaban en las 339
posiciones sin detección actual del prefijo. Los 221 inicios con
detección no tuvieron agotamientos pero hubo cuatro pérdidas de
asignación en cada ruta. Los 11 fallos de asignación de B se
repartieron en 7/339 sin prefijo y 4/221 con él. Esta observación
motiva separar las dos causas en la nueva serie.

Además de las comparaciones previstas se compararán sesiones por pares
del mismo modo, por ruta. Se incluyen todos los pares posibles de
reinicios admitidos de los dos bloques, sin sustituir ausentes. Se
separan empates en el número de aceptaciones de las 80 posiciones.
Entre quienes tengan distinto número de aceptaciones se informará
cuántas veces la sesión con más lecturas aceptadas tuvo mayor T11
y menor L. Se restan medianas de observaciones asignadas en estratos
comunes de fase, RV, orden, paridad y geometría. Cada estrato tiene
igual peso. Se indica si falta cobertura. Se verifica también con el
cuarto temporal en la clave. El sentido de cada comparación viene
del total de aceptaciones y no establece causalidad. Los pares
comparten reinicios.

Para separar el papel del control, dentro de cada ruta se emparejará
cada falta de asignación con los aciertos del mismo reinicio, fase,
orden y paridad, sin imponer geometría no observable. Se informarán
cobertura, diferencias de medianas de mérito y margen dentro de
estrato, media por reinicio y después entre reinicios. Un segundo
contraste incluye prefijo detectado o ausente en la clave. La
ausencia de pares en alguno de los grupos se informa por separado.
No se confunde el mérito del PCFICH primario, normalizado por suma
de magnitudes, con la medida auxiliar normalizada por energía.

## Referencia independiente de código

Se revisaron antes de medir las rutinas
[pcfich.c de srsRAN 4G](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/phch/pcfich.c#L92-L109)
y [regs.c](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/phch/regs.c#L447-L471),
revisión 9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a,
AGPL-3.0-or-later. Solo consulta de la lógica, sin copiar código nuevo
ni afirmar una ejecución de este otro receptor en la placa. La fórmula de
ubicación de los cuatro grupos es compatible con la usada por COAST para
50 bloques. El selector de srsRAN inicializa su puntuación máxima en cero
y conserva el primer índice si ninguna correlación es positiva. COAST
elige la mayor incluso cuando todas son negativas. Los esquemas de
representación de signo y las escalas no se comparan directamente.
Por ruta, separar los méritos negativos, cero redondeado y positivos,
y revisar si alguno de los negativos determinó una elección distinta
de la primera. Esto solo limita la influencia de esa inicialización
con las puntuaciones locales. No se fuerza ningún valor de CFI.
