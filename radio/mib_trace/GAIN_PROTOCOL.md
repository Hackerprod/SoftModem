# GAIN · Pilotos renovados, amplificación y lectura de SIB1

[Antecedentes de recorte](GAIN_HISTORY.md) · [Giro de los pilotos](ANGLE_RESULTS.md)

La comparación física se limita a recepción pasiva de información
pública de difusión en el ESP32-S3. Se conserva la reserva de GPS y
MicroCore. Sin perfiles ni transmisión. No se captura contenido
privado, identificadores, ubicación, muestras de radio ni mensajes.
La verificación local de aritmética y lectores queda fuera del
recuento de radio. No se cambia el dictamen de POWER, CONFIRMHOLD
ni ANGLE.

## Qué se cambia y qué permanece común

Ambos brazos usan el mismo receptor temporal aplicado en ANGLE tras
las ocho posiciones de calibración. Mantener sin cambios la reserva
de pilotos, renovación en s4 y s8, giro y su historial, cuantizador,
máscaras de control, JOIN, turbo, CRC y estructura estricta. El brazo U
envía al cuantizador las entradas originales. El brazo W introduce un
factor de fiabilidad de canal antes de cuantizar. Una sola decisión
por oportunidad. La programación es independiente de los resultados
y se mantiene durante toda la pareja.

La tabla de cada pareja de recursos tiene dos coeficientes complejos
x e y. P = |x|² + |y|² y g es la ganancia original de normalización.
La ecualización usa exactamente el mismo resultado en U y W. Cada
pareja aporta cuatro componentes. Para W multiplicar las entradas
originales antes de limitar a ±127 y truncar, por P dividido por la
media de P de las parejas realmente utilizadas con esa misma versión
del canal. La calibración usa exclusivamente el cálculo original.
La interpretación de este factor es relativa. P carece de calibración
física y los cambios de ganancia del receptor también pueden afectarla.

Mantener las tres épocas causales desde CFI hasta s3, s4 a s7 y
s8 a s13. Contar las veces que se usa cada pareja, incluyendo
la geometría con CRS y la exclusión central en s5 y s6. Las cantidades
previstas de pares por bloque de recursos en la primera época son
16, 12 y 6 para CFI de 1, 2 y 3. La segunda época usa 20 por bloque
menos 12 en cada bloque central que se omite en s5 y s6. La última
usa 32 pares por bloque. Cada mitad de esta última repite 4 + 6 + 6
pares por bloque, de modo que su media coincide con la de la cola
s11 a s13. Comprobar estos recuentos frente a los efectivamente
procesados y E. Se prohíbe sustituir silenciosamente una época por
otra, repetir la decodificación o calcular una tabla completa paralela.

## Qué se mide

En cada asignación posterior a la calibración se observan los ceros
y los recortes de U y W sobre los mismos símbolos. Separar los
resultados de la cuantización de la dispersión D0, D1 y D11, que se
calcula sobre el canal temporal común antes de aplicar W. Los
contadores del receptor primario corresponden solo al brazo que se
aplicó. Mantener T01, T23 y T11 y la proyección real de s11 del
estimador aplicado. La observación no altera la decisión ni puede
hacer válida una lectura rechazada.

En la cola de cada lectura, n = 16 veces el número de bloques de
recursos y N = 4n. Para la concentración C se usa la ganancia g por
pareja de recursos. Para la relación R se repite P en sus cuatro
componentes. X es el valor absoluto de cada componente ecualizada
antes de la ponderación, la escala del cuantizador y el recorte.
Con μ la media de X y Pm la potencia media de las parejas de la cola,

~~~text
C = (Σ g)² / (n Σ g²)
R = Σ P (X − μ)² / (Pm Σ (X − μ)²)
~~~

C pequeña identifica una ganancia concentrada en pocos pares.
R por debajo de uno indica que la varianza de las magnitudes se
concentra en componentes de P relativamente baja. R igual a uno
representa igualdad de los promedios ponderado y simple de la
desviación cuadrática. El contraste no usa una clasificación por
umbral de error. Una caída de la P media final respecto a la inicial
tampoco identifica por sí sola una causa física. Medir ambos fenómenos
sin excluir las lecturas con mala calidad.

Para W usar P de la misma expresión real empleada al construir
smooth_gain desde x e y, incluso con g nula. No recuperarla como
2/g. Potencias medias de las tres épocas positivas, cálculos finitos,
conteos exactos. U y W deben ser válidos incluso en sombra. Para R
evitar la resta de cuadrados grandes mediante momentos centrados
estables de las componentes o grupos de cuatro, usando al final la
media común sin peso. Si la varianza es cero indicar R ausente con
valor binario cero y bandera propia. No deducir esto de D11 redondeada.
Si se define R exigir 0 ≤ R ≤ n. C se cuantiza al entero más próximo
en diezmilésimas y debe corresponder a [1/n, 1] o [1/n, (n−1)/n]
si existe alguna g nula en la cola. Admitir medio paso de resolución
y el margen de redondeo float32 de hasta 0,05 unidades enteras.
Una cola enteramente nula ya incumple la validez del cálculo de D.
No recortar ni sustituir valores no válidos.

## Formato de auditoría

Sustituir el observador AG1. Conservar Y1 y su cierre. En la misma
reserva de 8192 bytes usar 96 filas de 28 bytes y ocho uint16 de
recortes de calibración, total previsto de anchor_sweep 8176. Comprobar
estáticamente dimensiones y alineación. Paquetes G1 antes de Y1.
Dos rondas de 48 líneas en orden, cada línea con G1, espacio y 92
caracteres base64 canónicos. Cierre G1END count=48 err=0. La sección
gain de cada sesión contiene packets, count y err.

* Cabecera little-endian de 8 bytes <BBBBI con versión 1 o 129,
  índice de pareja j, modo, inv real y CRC32 encadenado de cuatro
  cuerpos Y1 de 101 bytes sin su CRC, en orden ronda y luego posición
  PH8+2j y PH9+2j. Si j < 16, añadir al cálculo al final los dos
  cuerpos Y1 de la calibración PH floor(j/2), en orden de ronda.
* Dos filas consecutivas <7Hh3f para primera y segunda. En orden
  banderas, zeroU, clipU, zeroW, clipW, Z+, C, P11B con signo
  en diezmilésimas, potencia media inicial, final y R como float32.
  P11B es la proyección real de ANGLE con el canal B en s11. Exigir
  |P11B| ≤ 10000 y |P11B| ≤ T11B + 1.
* Banderas desde el bit 0. W planificado aun sin asignación, presente
  si y solo si asignación fiable, W aplicado si y solo si presente y
  planificado, error que veta la fila, R definido, recorte U en cola,
  recorte W en cola, Z+ en cola, alguna g nula en cola. Resto cero.
  Sin asignación solo el bit de planificación puede valer uno.
  Exigir entonces todos los demás bytes de la fila a cero.
* Byte 64 con el byte bajo del recuento de recortes de la calibración
  i para j=2i, byte alto para j=2i+1. A partir de j=16 vale cero.
  Cierran cuatro bytes de CRC32 sobre los primeros 65. Exigir
  copias idénticas salvo versión y CRC exterior. Solo durante el
  informe posterior se permite una cesión por línea.

Se considera cero una componente con magnitud <1, recortada si >127,
Z+ si pasa de no cero en U a cero en W. Z− = Z+ + zeroU − zeroW.
Comprobar 0 ≤ Z+ ≤ min(zeroW, E−zeroU) y su equivalente para Z−.
Cada recorte en cola exige recorte en el bloque y cada Z+ de cola
exige Z+ positivo. Sin el indicador de cola no se puede superar la
capacidad del resto. Verificar zero+clip ≤ E y las capacidades por
época. En cada posición, exigir SMT.zero del brazo aplicado. Para
calibración comprobar clip ≤ E−zero y cero recortes si falta grant.
Cuadrar componentes, ceros, recortes y bloques recortados por clase
de CRC con GAP incluyendo calibración. Solo se reconstruye cb+cr
en aceptaciones, y cx en fallos. CRC y UPER se auditan por separado.

## Calendario, controles y decisiones previas

Una sola imagen para los tres bloques. No elegir, editar, extender
ni sustituir reinicios. Control técnico gaincheck.json con modos 23
e inversión 00. Admitir únicamente dos reinicios íntegros, sin
vetos, incluidos 416 Y1, 192 G1, ocho sondeos, 208 inspecciones
por subtrama, calendario íntegro de 206 intervalos con paso dos y
duración positiva. Reportar cadencia y resultados sin filtrar por ellos.
Después del control abrir gain_a.json y gain_b.json con cuatro
reinicios cada uno, modos 2323 en ambos, inversión 0011 y 1100
respectivamente. Terminar el segundo bloque cualquiera que sea el
resultado del primero. Aplicar las comprobaciones de ANGLE de sondeos,
banco, memoria, recuentos, plan, máscara, sumas y decisión primaria
sin observación alternativa. La inversión inv también cambia el orden
de los sondeos y se comprueba explícitamente en cada caso.

En cada reinicio hay 104 posiciones, ocho para calibrar y 48 parejas
posteriores. La pareja j desde cero recibe el peso W si j módulo 4
es 1 o 2, invirtiendo esta elección cuando inv vale uno. Así UWWU,
o su complemento WUUW, cruza ambas paridades de renovación en s8.
Mantener este orden incluso si falta alguna asignación. Hay 24 parejas
por brazo, doce de cada paridad por brazo. Igual número de cada
inversión por modo y bloque. Modo 2 usa las fases 0 y 4 con RV0 y RV3.
Modo 3 usa 2 y 6 con RV2 y RV1. Fase y RV están ligadas, por lo que
un efecto de modo no identifica su origen. Dos posiciones adyacentes
de brazos distintos tampoco son las mismas muestras. Los recortes
en sombra sí usan exactamente las mismas componentes.

Exigir los ocho reinicios íntegros para seleccionar. Comprobar 1664
Y1, 768 G1, 832 inspecciones por subtrama, 32 sondeos,
alt estrictamente inferior a 250000, todos los vetos heredados y
824 intervalos de dos pasos con 0 < ciclos ≤ 9600000 a 240 MHz,
incluyendo la calibración y la transición. Mostrar por separado los
siete intervalos de calibración, el de entrada y los 95 internos.
Comparar los 68 prefijos disponibles de 96 posiciones y los 18 barridos
de 104 de las 16 series históricas desde spancheck hasta angle_b
incluidos los fallidos, las dos rondas disponibles, el nuevo control
y los dos bloques. Prohibida la reutilización de registros. Desglosar
todo intento y todo veto. No imputar una calidad al faltar la asignación.
Una infracción de integridad invalida la selección y deja los datos
íntegros restantes como descriptivos. Inconsistencias del cálculo
nunca se sustituyen por el otro brazo.

Dos desenlaces obligatorios sobre las 192 parejas programadas por brazo.
Primero, éxito estricto de la primera oportunidad. Segundo, al menos
un éxito estricto en la pareja contando también las recuperaciones
con suma permitida. Ausencias cuentan como oportunidades sin éxito.
La selección de W requiere en cada desenlace al menos 20 aciertos más
que U, aumento en al menos cinco de ocho reinicios y diferencia
estrictamente positiva en los dos bloques y en los dos modos agregados.
Resultados por bloque y modo también por separado. Con U ≥ 173
el techo impide seleccionar incluso con W perfecto. Informar ese
límite sin modificar el criterio. Solo un PASS íntegro da pie a
proponer validación continua exclusiva de W.

## Contraste de dispersión

En las primeras posiciones de U con asignación fiable tras calibrar,
clasificar por aceptación estricta y estratificar en cada reinicio por
fase, RV, geometría de asignación (inicio y longitud), K, CFI y
paridad del ajuste en s8. Un punto si R del fallo es menor que R del
acierto, medio en empate y cero si mayor. Promediar todos los cruces
acierto y fallo por estrato comparable, luego los estratos por igual
dentro del reinicio y los reinicios por igual dentro de su grupo.
Indicar ausencias, estratos sin contraste, R sin definición y cruces
dependientes. Una sesión sin comparación o una primera U fiable sin
R deja la hipótesis sin evaluar. Con cobertura en los ocho reinicios,
exigir simultáneamente mediana de R en todos los fallos fiables
de primeras U inferior a 1 y puntuación superior a 0,5 en al menos
tres de cuatro reinicios de cada bloque, además de media de puntuación
superior a 0,5 en cada modo dentro de cada bloque. Usar los valores
registrados sin redondeos para la decisión. Analizar W por separado.

Informar el mismo contraste descriptivo para C, P final/inicial,
T01, T23, T11, P11B y D0, D1, D11, invirtiendo la dirección para D.
Mostrar medianas por aciertos y fallos, por sesiones con todas las
parejas recuperadas o con pérdidas cuando se puedan comparar en el
mismo bloque y modo. Separar primeras, segundas sin suma y segundas
con suma, recortes, ceros nuevos y recuperados y sucesos en la cola.
No convertir D en EVM ni los cruces con lecturas compartidas en
réplicas independientes. El resultado de asociación y la selección
de W son independientes. La continuidad de una variante aislada no
se infiere de la intercalación.

## Antes de medir

Pruebas C con referencia independiente de doble precisión para
geometrías, bordes, región central, desplazamientos, paridades y
renovación en s4 y s8. Probar canal plano y escala común, concentración
de residuos en débil y fuerte, dispersión nula, potencias nulas y
no finitas, signos y límites en 0, 1 y 127 y sus vecinos. Probar
conservación de U, cálculo en sombra, banderas, ausencias, versiones,
ambas inversiones y modos, bytes de calibración, CRC, enlace,
calendario, alteraciones y repetición. Ejecutar lectores con y sin
optimización de Python. Verificar fuentes, modo solo recepción,
secciones del binario y huella de la imagen instalada.
Sol B validó el plan con estos controles antes de la implementación.
