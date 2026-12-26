# TONE · Efecto de conservar el canal de cada tono

El contraste diagnóstico anterior [BOUNDARY](BOUNDARY_RESULTS.md)
encontró una relación entre dispersión tras la ecualización y errores
de signo. Aquí se cambia únicamente la forma de combinar dos elementos
vecinos. Las dos rutas usan siempre el mismo canal temporal. El control
se llama A en este ensayo y corresponde a la rama B de BOUNDARY.

## Qué cambia

En las ocho primeras posiciones se conserva exactamente la calibración
anterior, canal crudo activo y canal suavizado en observación. Después,
se mantienen la sincronización, los cuatro canales filtrados, la
renovación de s4 y s8 con la misma paridad, las referencias reservadas
y todos los controles. Mismo seguimiento a partir de la fase cruda, con
independencia de la decisión del decodificador.

Para cada pareja ordenada de elementos a,b se usan los puertos x,y
según el turno de diversidad, 0 y 2 o 1 y 3. xa y xb son las respuestas
interpoladas del puerto x. ya e yb son las del puerto y. r0 y r1 son
los símbolos recibidos. Se define g(U,V) igual a 2 dividido por la suma
de sus módulos cuadrados si esta supera 1e−9 y cero en otro caso.

- A usa X=xa+xb e Y=ya+yb para ambas salidas con la ganancia g(X,Y).
- B usa U=2xa, V=2yb y W=2xb, Z=2ya. Calcula cada salida por separado.

~~~text
z0 = (conj(U) r0 + V conj(r1)) g(U,V)
z1 = (conj(W) r1 − Z conj(r0)) g(W,Z)
~~~

Así se conserva la escala de la ruta previa cuando los dos tonos tienen
el mismo canal. Ninguna rama incorpora un factor raíz de dos adicional
ni ponderación nueva por confianza. El orden de las componentes y la
escala 20 del demodulador quedan fijos. La segunda ruta es un filtro
adaptado. Puede dejar términos cruzados cuando cambian las amplitudes
entre tonos. También puede amplificar el ruido.

La idea de los índices por puerto y elemento y las potencias por salida
procede de [srsRAN 4G, precoding.c, líneas 698 a 755](https://github.com/srsran/srsRAN_4G/blob/9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a/lib/src/phy/mimo/precoding.c#L698-L755)
en el commit 9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a bajo AGPL-3.0-or-later.
Se adaptan las ecuaciones a la normalización, los recursos y el formato
de este receptor. El decodificador de referencia no se ejecuta en la placa.

## Qué se mide

D0, D1 y D11 se miden antes de la cuantización para A y B sobre la
misma asignación. El campo QUAL contiene D0 y D1 del promedio y SMT los
de la ruta por tono después de la calibración. En SPAN, d11a y d11b son
las dispersiones respectivas en la última zona. Las diferencias D se
calculan como valor por tono menos control. Se conservan los tres
contrastes independientes de calidad del estimador temporal frente al
crudo. T01, T23 y T11 del canal que se usa en **ambos** métodos son
smt.t01, span.t23b y span.t11b. Los tres campos crudos comparan el
estimador compartido con su origen y no constituyen una ventaja de B.
La medición del ángulo sigue siendo la original.

Solo se decodifica el método asignado antes de disponer del resultado.
Los signos, el CRC, la interpretación de SIB1 y la suma de dos intentos
corresponden a esa ruta. Nunca se atribuye una decodificación a la otra.
Las definiciones de asignación, directa, rescatada, sin referencia y
sin confianza son las de [TRUTH](TRUTH_PROTOCOL.md). Se mantienen
las comprobaciones de [BOUNDARY](BOUNDARY_PROTOCOL.md) sobre las dos
rondas de TR1 y Y1, las máscaras y los contadores de inicio y cierre.
La referencia de signo depende del propio decodificador.

## Pruebas antes de medir

Exigir la huella de la ruta anterior
`8C8F0D9AC7817EC85826DEB58E866A309ABCE15A90733A007B81969C69D663CF`
y la misma fuente de aplicación. Comprobar localmente las funciones
del receptor con aritmética binaria de 32 bits, sin fusionar operaciones.
En los vectores de comprobación el control A debe reproducir exactamente
las cuatro componentes del B anterior. La calibración debe reproducir
también ambos resultados anteriores. Comprobar referencias y huecos,
pares ordinarios y con pilotos, seis desplazamientos, ambos lados del
centro, las dos paridades, canales iniciales y tras s4 y s8.
Verificar orden de signos, ganancias cerca del límite, canal plano,
cambio de fase y diferencias de amplitud. Un control negativo debe
detectar la inversión de un signo y el intercambio de las ganancias.
Ningún vector de esa verificación constituye una observación física.
Revisar los símbolos de la imagen y verificar la escritura de la
partición de aplicación. Solo recepción de información pública en
la placa, sin emisiones, registro de red, credenciales, identificadores,
datos de abonados o exportación de muestras.

## Controles en la placa

Dos reinicios de 96 oportunidades, orden 23 e inversión 00. Mismo
binario para control y evaluación. Exigir las mismas verificaciones que
BOUNDARY de reserva, 44 TR1, 384 Y1, 192 inspecciones de cada subtrama,
ocho sondeos, 190 intervalos positivos de dos pasos y referencia útil
en ambas sesiones. Comprobar orientación de las directas. Para abrir
la serie no se exige un efecto favorable en el contraste de calidad
ni un número mínimo de aciertos de una de las dos variantes. Informar
los intervalos que exceden 40 ms por separado.

## Serie independiente de comparación

Ocho reinicios nuevos de 96 oportunidades, orden 23232323 e inversión
00111100. Ocho posiciones de calibración y 44 parejas por reinicio,
con 22 en cada ruta. Conservar el reparto ABBA o BAAB y la paridad de
s8 del [plan SPAN](SPAN_PROTOCOL.md), incluso ante una lectura fallida.
No juntar controles con la serie, repetir intentos, retocar umbrales
o sustituir registros ausentes. Aplicar las condiciones siguientes.

1. Integridad en los ocho intentos. Deben recibirse 176 TR1 y 1.536 Y1
   íntegras, cubrirse 768 oportunidades en cada subtrama, pasar los 32
   sondeos y cada veto de máscara, SF6, asignación y memoria. Verificar
   orientación de las directas y contar todos los casos sin referencia.
2. Sobre cada asignación fiable después de calibrar, incluso con CRC
   fallido, medir diferencias emparejadas. En al menos cinco de ocho
   sesiones las tres medianas de D deben bajar simultáneamente y las
   tres de T del canal compartido deben superar las del canal crudo.
   Exigir también en todas las observaciones agrupadas D11 menor y
   T11 mayor. Los empates no suponen mejora.
3. Contar las parejas con al menos una aceptación estricta. B debe
   superar a A por al menos 18 de las 176 previstas por método y
   ganar en al menos cinco de ocho sesiones. Informar las directas y
   las dependientes de la suma por separado.
4. Informar el contraste de signos de B con las condiciones de TRUTH.
   Ocho sesiones comparables, media positiva y al menos siete positivas
   para corroborar que las primeras lecturas rescatadas tienen más
   discrepancias. No confundir esa diferencia con la ventaja entre
   ecualizadores. Informar A de forma descriptiva.
5. Exigir 760 intervalos positivos de dos pasos, dentro de 40 ms por el
   contador de la placa sin redondear. Separar la calidad y las pérdidas
   de oportunidades de los excesos de tiempo.

Solo si se cumplen todas estas condiciones procede un ensayo independiente
de continuidad [HOLD](HOLD_PROTOCOL.md) con cuatro nuevos reinicios,
ocho de calibración y 96 activos, los doce bloques de ocho cubiertos y
racha de pérdidas no mayor que ocho en cada reinicio. La serie continua
requiere sus propios contadores. No cabe en TR1 para 44 parejas y no
se usará ese informe con 48. No se modifica el firmware de producción,
MicroCore ni la salva del GPS.
