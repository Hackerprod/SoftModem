# CONFIRM · Estimación temporal y continuidad del mensaje SIB1

El objetivo es confirmar en observaciones nuevas si la actualización de
los canales estimados con pilotos reduce la dispersión tras ecualizar y
aumenta las lecturas estrictas. La evidencia de [BOUNDARY](BOUNDARY_RESULTS.md)
fue diagnóstica. [TONE](TONE_RESULTS.md) quedó descartado. Esta serie
no cambia esas decisiones ni permite sustituir intentos anteriores.

## Hipótesis y tratamiento

Se parte de las rutas de BOUNDARY. A es el canal original y B el temporal
con combinador por promedio, renovación en s4 y s8 y referencias de
validación reservadas en s7, s8 y s11. Mismo seguimiento de giro en
ambos y una sola decodificación según el turno, decidido de antemano.
No ajustar el receptor según los resultados.

Fuente dl_rar.c de toda la fase idéntica a BOUNDARY, SHA-256
`8C8F0D9AC7817EC85826DEB58E866A309ABCE15A90733A007B81969C69D663CF`.
En la aplicación BOUNDARY, con huella
`868E93109AD822378D360B14CC8D23552C4E5859CD7CC190175AD72C868B39F2`,
cambiar únicamente el informe final para ceder un tick tras cada línea
Y1, incluida la última. Este paso se ejecuta después de terminar el
barrido. Las dos rondas, su contenido y sus controles se mantienen intactos.
Es una precaución ante la pérdida anterior de una de las copias. El
origen de esa pérdida sigue sin localizarse.

Toda la prueba usa el receptor físico ESP32-S3 para difusión pública en
modo pasivo. Solo se extraen indicadores agregados y mediciones sin
identificación. Sin emisiones, perfiles, registro de red, contenido de
mensajes, muestras de radio ni datos privados. Sin cambios en el GPS,
sus copias de recuperación o MicroCore. La validación local de funciones
y de lectores se separa de las medidas físicas.

## Orden obligatorio

1. Verificar las dos fuentes frente al control y comprobar las pruebas
   del lector antes de medir. Conservar las verificaciones de imagen,
   memoria, SI y control negativo de [BOUNDARY](BOUNDARY_PROTOCOL.md).
2. Control técnico de dos reinicios 23 con inversión 00. Ocho posiciones
   de calibración y 44 parejas de dos por reinicio. Exigir 44 paquetes
   TR1, 384 Y1, 192 inspecciones por subtrama, ocho sondeos, 190 intervalos
   positivos de dos pasos, orientación de signos correcta y referencia
   útil en cada reinicio. Informar aparte el límite de 40 ms. El control
   técnico permanece fuera de la comparación y su resultado de aciertos
   no influye en el inicio de la siguiente fase.
3. Verificar la misma imagen y medir una sola serie nueva de ocho
   reinicios 23232323 con inversión 00111100. Mismo reparto ABBA o BAAB
   y paridad de s8 de [SPAN](SPAN_PROTOCOL.md). Cada sesión contiene
   8 posiciones de calibración y 44 parejas, 22 por método, 11 de cada
   paridad por método. Ni la calidad de la señal ni el resultado del
   CRC pueden motivar sustituciones. Una sesión fallida permanece como
   tal. Rechazar barridos Y1 duplicados entre las fases o dentro de ellas.
4. Solo si pasa la selección, tras validación D, probar la continuidad
   con el plan de esta página en un archivo nuevo.

## Condiciones de selección

Se informa individualmente cada condición. Exigirlas todas antes del
ensayo continuo.

- Ocho sesiones íntegras. 176 TR1, 1.536 Y1, 768 inspecciones SF5 y 768
  SF6, 32 sondeos y todos los controles heredados. El veto de la
  hipótesis de control SF6 es vinculante. Mantener ambas rondas
  completas y verificadas por orden e integridad. Comprobar la
  orientación de las directas frente a la inversión y la rotación.
- 760 intervalos positivos de dos pasos y como máximo 9.600.000 ciclos
  cada uno, sin tolerancia adicional, en el reloj de 240 MHz del receptor.
- Evaluar ambas rutas en las mismas asignaciones fiables tras calibrar,
  incluso cuando falla la lectura. Exigir en un mínimo de cinco sesiones
  que las tres medianas de las diferencias B menos A de D0, D1 y D11
  sean estrictamente negativas y las de T01, T23 y T11 estrictamente
  positivas a la vez. Exigir también D11 y T11 favorables en la mediana
  de las diferencias de todas las observaciones agrupadas.
- Contar cada pareja con al menos una aceptación estricta una sola vez.
  B debe conseguir al menos 18 más sobre las 176 previstas por método
  y ganar en al menos cinco reinicios. Informar aparte primeras directas,
  segundas sin suma, rescatadas por suma, fallos y ausencias.
- Para el contraste de signos de B mantener [TRUTH](TRUTH_PROTOCOL.md).
  Ocho reinicios comparables, diferencia de tasa de errores de las
  rescatadas menos la de directas positiva en al menos siete y media
  positiva dando el mismo peso a cada estrato y después a cada sesión.
  Excluir los ceros del denominador y reportarlos. Esta diferencia
  describe las primeras lecturas con una referencia interna disponible.
  No mide por sí sola la ventaja entre métodos.

## Aciertos frente a fallos

Separar los dos métodos y los intentos iniciales de las segundas
lecturas. Para el contraste principal de calidad por desenlace tomar
las primeras fiables de cada pareja sin condicionar a la existencia de
una referencia de signos. Incluir las fallidas aunque también falle la
segunda lectura. En el control A usar los indicadores originales de
piloto y dispersión. En B usar los del estimador temporal. Aplicar
[BALANCE](BALANCE_PROTOCOL.md) dentro del mismo reinicio, método, fase,
versión de redundancia, inicio y ancho de la asignación, K y CFI.
Indicar comparables, empates y casos sin contraste. No convertir
asignaciones ausentes en medidas de mala calidad.

## Verificación continua condicionada a la selección

La imagen de continuidad confirmhold se deriva de make_scratchhold con
la misma pausa después de cada línea Y1 y la misma fuente de enlace
descendente. El registro TR1 para 44 parejas se omite porque esta fase
tiene 48. Confirmar las reservas y el calendario al generar la imagen.
CONTROL, selección y continuidad son tres conjuntos disjuntos.

Cuatro reinicios 2323 sin inversión. Ocho puestos crudos de calibración
y 96 oportunidades consecutivas únicamente B con la paridad de s8
prevista. Exigir 832 paquetes Y1, 416 inspecciones por subtrama, 16
sondeos y todos los controles anteriores aplicables. Comprobar los
contadores de máscaras, la compatibilidad de cada suma y la confianza
de las dos fuentes. Cada reinicio necesita 95 intervalos en B positivos
de dos pasos y como máximo 9.600.000 ciclos, al menos una aceptación
estricta en cada bloque fijo de ocho de los doce y racha de fallos
no mayor de ocho contando los extremos. Separar los 28 intervalos
iniciales y las cuatro transiciones de entrada al método temporal.

Informar por sesión 89 ventanas móviles y 48 parejas, todas las rachas
máximas por inclusión y las dos lecturas que las delimitan cuando
existen. Clasificar ausencia de asignación, fallo de CRC o de validación
final. Determinar cuánto cambia la dispersión y la calidad de los
pilotos en fallos comparables. Aplicar el contraste principal por
sesión a las primeras fiables. Separar las segundas por uso de la suma.
Registrar como no disponible cada borde o contraste ausente. La fase de
larga duración tiene su propio protocolo posterior.

## Diagnóstico en caso de fallo

Conservar el resultado negativo. Comparar el intervalo medido con el
intervalo de la malla reconstruido sumando la variación del anticipo,
sin sustituir el tiempo observado. Distinguir pérdidas de asignación,
empeoramiento de la dispersión aun con buenos pilotos y degradación de
ambos. Informar sobre fase y versión de redundancia y los componentes
cuantizados a cero. Los diagnósticos no reabren ningún criterio.
