# EARLY · Referencia temporal de la primera parte del mensaje

[Ensayo previo](SEVEN_RESULTS.md) · [Comparación que motiva la intervención](SEVEN_QUALITY.md) · [Origen de la predicción con desplazamiento retenido](SEVEN_BASELINE.md) · [Admisión y magnitud](TIDE_PROTOCOL.md)

## Hipótesis fijada antes del ensayo

Cuando se llega a s4 hay una nueva referencia de los puertos 0 y 1.
La captura completa ya contiene esa referencia. Se contrasta si
utilizarla para los primeros símbolos de datos, manteniendo intactos
el control y la parte posterior del mensaje, reduce la dispersión temprana
y aumenta el número de mensajes de difusión SIB1 aceptados en la placa.
La señal puede cambiar o estar contaminada y un piloto adicional puede
empeorar la estimación. Se registran también las pérdidas que cause.

El análisis anterior encontró diferencias de D0 entre los dos extremos
del barrido. D0 incluye desde el primer símbolo de datos hasta s6.
Por ello no localiza el deterioro dentro de ese tramo. T01 compara
con pilotos de s7, posteriores a la región que queremos aislar.
Los registros históricos no guardan muestras para reconstruir esa
región. Se necesita una medición nueva. El resultado primario es la
aceptación del mensaje. Las medidas de calidad ayudan a interpretarlo.

## Intervención

A y B aplican el mismo inicio de la ruta B de PRISM en los huecos
del prefijo a partir de PH8. Las identidades no heredan desplazamiento.
Se vuelve a la estimación de PRISM con la ponderación W, sin la
renovación de s7 probada en SEVEN. No se modifican el control,
el criterio de aceptación, los parámetros de radio, la selección de
CFI, el CFO ni la versión de redundancia.

1. Ambas rutas demodulan por anticipado la referencia de s4 de la
   misma ventana de SF5. Se exigen cobertura de FFT e interpolación
   completas, idéntico origen y el mismo CFO. Al llegar normalmente
   a s4 se vuelve a usar la demodulación de referencia. Se cotejan
   los pilotos. El adelanto no puede modificar las tablas originales.
2. En cada puerto 0 y 1, se estima el canal de s4 en los nodos de s0
   únicamente donde hay dos pilotos contiguos de s4 a ambos lados del
   nodo, de la misma asignación y del mismo lado de DC. El promedio
   de ambos es la estimación alineada. Su diferencia compleja respecto
   del s0 filtrado es la corrección en ese nodo. Sin soporte vale
   cero. Se interpola en frecuencia la corrección entre nodos de s0
   de ese mismo segmento sin extrapolación ni cruce de DC. Si el tono
   coincide con un nodo se usa su valor. Fuera del intervalo de nodos
   del segmento la corrección es cero.
3. Solo la ruta tratada modifica una copia local de la pareja temporal
   al ecualizar los datos desde el símbolo CFI hasta s3. Para cada
   pareja se suma a x la corrección en sus dos tonos, multiplicada
   por el cociente de tiempos entre el centro de la FFT actual y el de
   s0 respecto del intervalo entre s0 y s4. El centro relativo se
   calcula a partir de sym_offsets con división en punto flotante.
   El puerto sigue la paridad original. Se conserva y. Se recalcula
   la ganancia de normalización local. La ponderación de fiabilidad
   W sigue saliendo de la pareja temporal original sin corregir.
4. Las renovaciones de s4 y s8 se realizan sobre sus entradas sin
   intervención. Desde s4 hasta s13 se cotejan localmente huella y
   número de componentes, incluidos los valores anteriores al peso
   y los pesos, en el mismo orden. La huella es una comprobación
   práctica, susceptible de colisión. No se exige igualdad del
   estado acumulado del decodificador si cambió una entrada temprana.
   Las huellas se eliminan y no salen del dispositivo.

## Mediciones y contrato

* De es la dispersión de las magnitudes de las componentes QPSK
  posteriores a la ecualización y anteriores al peso desde el primer
  símbolo de datos hasta s3 inclusive. Dm corresponde a s4, s5 y s6,
  con los elementos centrales excluidos según el mapa original.
  Se usa el mismo estimador que D0. D0 no se obtiene promediando
  dispersiones. D1 y D11 se conservan, con la cola incluida en D1.
* I04 cuantifica la innovación compleja. Se acumula la energía de la
  diferencia entre la estimación de s4 alineada y la de s0 filtrada y
  se divide por dos veces la suma de energías de ambas. Se usan
  todos los nodos soportados de los dos puertos. Sin soporte, con
  energía nula o valor no finito en una asignación se veta la medición.
  Se registra el significado de las magnitudes incluso cuando no
  se valida el bloque. No se atribuye EVM ni error de bits.
* Conservar la igualdad del F1 de control de las dos rutas en memoria
  antes de reutilizar sus seis bytes redundantes. C1 versiones 5/133,
  F1 7/135, Y1 3/131. Los seis primeros bytes de cada fila F1 son
  la observación de control común. Los 48 bits siguientes contienen
  De de A, De de B, Dm común e I04 común en ese orden de menor a
  mayor peso, doce bits por campo, little endian. Para un entero x
  en 0 a 10000 se guarda la parte entera de (4094 x + 5000) / 10000.
  El valor 4095 solo es válido simultáneamente en los cuatro campos
  y exactamente cuando falta asignación. No imputar calidad entonces.
* Los estados B de dos bits en C1 siguen el mapa de SEVEN. Cero
  sin asignación, uno con control, dos tratado sin cambio, tres
  tratado con cambio numérico. Mantener la misma decisión de control,
  inicio, geometría, fase, RV, máscaras y votos, y cotejar T01, T23,
  T11, Dm, D1, D11 e I04 a precisión original. Se permiten cambios
  de De, D0, recortes y decisión solo con intervención efectiva fuera
  de identidades. Con identidad o cambio nulo deben coincidir todas
  las medidas y el bloque si hay asignación. Comparar siempre los
  mensajes en toda doble aceptación. Mantener comprobaciones de memoria,
  número y orden, CRC, duplicados y enlaces de ambas rondas de transporte.

## Admisión, calendario y decisión

El instrumento nuevo se compara con PRISM y SEVEN en PC antes de
medir. Comprobar aritmética, soporte para cada desplazamiento de piloto
y las 1.275 asignaciones posibles, extremos y DC, orden de recorridos,
omisión y doble aplicación, ausencia de asignación, límites de ventana
y limpieza, indicadores y transporte, imagen y fuentes, configuración
de recepción exclusiva y símbolos de radio. La verificación en PC
no se contabiliza como señal recibida. Se conservan los registros de
SEVEN incluido el fallo de sintaxis de PROBE. La reserva histórica
debe crecer en un prefijo de 96 y un barrido de 104 sobre 110 y 60.

1. Dos controles técnicos en los modos 23 y con inversiones 00.
   Solo con 2/2 válidos se abren las series A y B de cuatro reinicios
   cada una, modos 2323, inversiones 0011 y 1100 respectivamente.
   B se realiza aunque A tenga vetos. No reintentar controles o
   reinicios ni sustituir faltantes. Mantener veto por transporte,
   señal, tiempo, memoria, asignación insuficiente y verificación
   del instrumento. Conservar contadores y categoría del veto, sin
   texto libre ni contenido de mensajes.
2. Conservar el calendario y reglas de identidad de
   [SEVEN](SEVEN_PROTOCOL.md). De PH0 a PH7 calibración. En PH8 a
   PH103, separados por 120 ms nominales, j es la parte entera de
   (PH−8)/2. Con j múltiplo de seis ambos brazos son de identidad,
   tratados si (j ≥ 24) XOR inversión. Hay ocho identidades por tipo
   y 80 comparaciones por reinicio. Se exige una asignación doble
   como mínimo en cada celda de identidad o contraste, fase, orden
   y paridad. El orden se alterna. No confundir 96 observaciones en
   unos 11,4 s con seguimiento de las 286 oportunidades a 40 ms.
3. La unidad es el reinicio. Solo con 8/8 admitidos evaluar por
   separado repetibilidad y magnitud según [TIDE](TIDE_PROTOCOL.md).
   Los fallos sin asignación cuentan en la decisión. Saldo de solo B
   menos solo A, mismo signo estricto en al menos cinco reinicios y
   en ambos bloques, ambos modos, los cuatro cruces, ambos órdenes
   y las cuatro fases. Magnitud absoluta mínima de 67/640. No se
   cambia el método de referencia ante evidencia insuficiente.
4. Separar las 128 identidades, las 640 comparaciones y las
   calibraciones. Describir De frente a Dm, D0, D1, D11 e I04 con
   asignación. Contrastar desenlaces y variación en fases y RV
   acopladas, orden, paridad, cuartos, prefijo, geometría, arranque y
   parejas a 48 posiciones de distancia. Informar aciertos, pérdidas,
   recuperación, censura final y rachas. No seleccionar por las medidas
   de calidad ni ajustar parámetros después de ver el resultado.

El diseño fue propuesto por Astra y revisado por Sol B. La intervención
temporal es una hipótesis local. Se hereda la procedencia de
[PRISM](PRISM_REFERENCE.md), [FOCAL](FOCAL_INTEGRITY.md) y
[SEVEN](SEVEN_INTEGRITY.md). Exclusivamente información pública de
difusión. No se guardan muestras, identificadores o tráfico. Sin
transmisiones, registro en red ni uso de credenciales. Se mantienen
MicroCore y la salva del GPS intactos.


## Precisiones de instrumentación previas al primer control

La condición de cambio efectivo se observa en el valor complejo
de x con precisión del procesador, después de sumar la corrección.
Un cambio pequeño puede no alterar las métricas cuantizadas. Se
comprueban los 200 pilotos de s4 por conteo y huella local en los dos
recorridos del símbolo. La región de soporte de la corrección y del
cálculo de I04 se limita a la asignación. El testigo de coincidencia
de la parte posterior incluye las componentes reales usadas por la
ruta con filtro y el valor del peso aplicado en ese punto.

El [primer control de SEVEN](SEVEN_RESULTS.md) terminó al recibir el
tercer sondeo. Para reducir ráfagas en la salida por cable se separan
los dos bancos de dos líneas al final de la medición. Se calcula la
espera con los caracteres emitidos, CRLF, diez bits por carácter,
la velocidad de la consola y un tick adicional. Esta pausa se aplica
después de adquirir y procesar la señal. Se conservan los cuatro
sondeos obligatorios y el rechazo cuando el formato es inválido.
No se da por diagnosticado el origen del fallo de SEVEN.

Los generadores y las pruebas conservan la licencia AGPL-3.0-or-later
de la cadena descrita en [SEVEN](SEVEN_INTEGRITY.md). La intervención
temporal se implementa en este proyecto. No se incorporó código nuevo
de srsRAN ni de NoModem para ella. La colocación de las referencias
sigue [3GPP TS 36.211, sección 6.10.1](https://www.etsi.org/deliver/etsi_ts/136200_136299/136211/16.08.00_60/ts_136211v160800p.pdf#page=146).
