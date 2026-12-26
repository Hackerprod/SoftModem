# EPOCH · Edad de los pilotos y distorsión en los últimos símbolos

Ensayo propuesto por Astra A. Solo difusión pública recibida en el
ESP32-S3. No se transmiten señales ni se usan credenciales. Fuente
derivada de REUSE y LATE, con transporte agregado derivado de SIGN.
Se mantienen las referencias y licencias de los ensayos anteriores.

## Dos preguntas distintas

1. Frente a A, el estimador inicial crudo, ¿el estimador temporal B
   mejora la calidad y la lectura estricta en parejas programadas?
2. Sobre las mismas muestras y partiendo de B hasta s10, ¿una renovación
   en s11 mejora la predicción de pilotos reservados y reduce la
   dispersión en la cola? El estimador previo P se utiliza en sombra.
   Este contraste aislado no mide por separado el efecto de s11 en CRC.

Numeración de símbolos desde cero. A, P y B usan las mismas rejillas
y una FFT por símbolo de datos. Solo la ruta programada alimenta la
decisión y la combinación. El seguidor TRACKED siempre usa el ángulo
original. Sin cambiar la búsqueda, la sincronización, la validación de
control, los criterios de aceptación ni las iteraciones del decodificador.

- A mantiene los cuatro canales originales de s0 y s1. B comienza con
  SMT y actualiza 0/1 en s4 y 2/3 en s8 como LATE. S7 se conserva
  fuera del ajuste para T01. Para T23 en s8 usar la predicción cruda
  de A y la predicción renovada de B en los mismos pilotos reservados.
- En s11, slot 11, símbolo local 4, usar crs_ref(11,4,1) y las
  posiciones de s4. Partiendo de la estimación de 0/1 ya reforzada
  en s4, renovar solo 0/1 y conservar 2/3 de s8. Mantener copia del
  par complejo y la ganancia anteriores para P. No reutilizar las
  reservas de prueba en el entrenamiento.
- En s8 y s11 entrenar con una de cada dos referencias en cada segmento
  de la asignación sin cruzar DC, con la paridad programada para cada símbolo.
  Para dos extremos consecutivos L,R a 12 tonos, mezclar al 50 % la
  estimación anterior en los dos nodos interiores y la interpolación
  (3L+R)/4 o (L+3R)/4. Para la referencia central reservada comparar
  las predicciones, medias de los nodos a ±3, mediante la coherencia
  compleja normalizada de QUALITY. En s11 comparar P y B. Cada
  segmento de w bloques aporta 2(2w−1) ajustes en s4 y 4(w−1) ajustes
  con 2(w−1) reservas en cada una de s8 y s11.
- Medir D0 y D1 de A y B, y D11 de A, P y B sobre todos los componentes
  sin cuantizar incluidos los ceros desde s11 hasta s13. Misma medida de
  dispersión de QUALITY. Contrastar el inicio observado en n0+80·nr, el
  conteo efectivo de 64·nr en las tres rutas y el final n0+n1. No
  sustituir ninguna medida ausente, no finita o sin contraste por cero.

## Contrato de los tres componentes

Derivar el generador de LATE y el transporte de SIGN. El módulo
epoch_phy.py define DECL literalmente con las siguientes estructuras
y transform(text) sobre make_late.downlink(text).

~~~c
struct late_row {
    uint16_t t23a, t23b, t11p, t11b, d11a, d11p, d11b;
    uint8_t flags, n4, n8, n23;
};
struct epoch_counts {
    uint8_t n11, nheld11, tail16;
};
extern struct late_row *late_current;
extern struct epoch_counts *epoch_current;
~~~

Aplicación y PHY se pasan los dos punteros solo en las inspecciones
posteriores a calibración. Banderas en los bits 0 a 5 por orden b, applied, parity, err,
done, parity11. Sin asignación conservar únicamente b, parity y parity11. Al calibrar las dos filas quedan a cero. Con asignación
válida, done=1, err=0 y applied=b. Marcar err ante cualquier fallo
de medición, preservar los límites y borrar la memoria al terminar.
Comprobar los contadores antes de estrecharlos. tail16 expresa el
conteo efectivo de la cola dividido exactamente entre 16. En QUAL
conservar las métricas crudas A y en SMT las de B, inclusive en filas
asignadas a A. Como en SIGN, SMT.b es 1 tras calibrar, SMT.applied=1
en asignación medible y SMT.zero se calcula sobre la ruta elegida.

Reservar 18 bytes por posición tras JOIN en g_x0 y tres por posición
en anchor_sweep en g_x1, comprobar estáticamente los límites a 96 y
104. No almacenar las muestras, los bits ni identificadores. Transmitir
al PC por cable en dos rondas al cerrar el barrido. Prefijo ASCII X1
y espacio, 140 caracteres en base64 canónico, salto de línea. Paquete
de 105 bytes en orden little endian, formato <BHBibbqhqB13hhBh10H7H7BI.
Tras los 80 bytes comunes de SIGN con versiones 2 y 130, las siete
métricas de calidad en escala 10000 y los siete octetos en el orden
de las estructuras anteriores y CRC32 IEEE de los 101 primeros bytes.
Terminar con X1END count=N err=E y exigir E=0. Verificar ambas rondas,
rangos, orden, integridad y concordancia como en SIGN, registrar
ausencias y daños. Rechazar discrepancias de dos copias válidas, índices
sin copia válida y controles inconsistentes. JSON grupo epoch, con i,
b, applied, parity, err, done, parity11, n4, n8, n23, n11, nheld11, tail16 y las
siete métricas anteriores. Conservar y auditar los informes comunes.

## Diseño y decisión antes de medir

Ocho reinicios, modos 23232323, inversión 00111100. En cada uno 96
posiciones, ocho iniciales de calibración cruda y 44 parejas de dos
intentos. Por brazo 176 primeras, 176 parejas y 352 lecturas previstas.
Para p=(i−8)//2, g,k=divmod(p,4), utilizar las siguientes expresiones
incluso cuando falta la asignación o la recepción ha fallado.

~~~text
b = (0,1,1,0)[k] ^ inv
parity = (k >> 1) ^ (g & 1) ^ (modo - 2)
parity11 = (k & 1) ^ ((g >> 1) & 1) ^ (modo - 2)
~~~

Son 11 parejas por cada paridad y brazo en cada sesión, 44 por
combinación de las dos paridades y brazo en la serie. No reemplazar
sesiones. Informar primeras válidas, fallidas y sin asignación por
sesión, modo y paridades. Comparar las primeras aceptadas y fallidas
por ruta, reinicio, fase, RV, geometría, K y CFI como en SIGN.

Se requieren simultáneamente en cinco o más de los ocho reinicios
las seis medianas de diferencias emparejadas favorables. Frente a A,
B debe reducir D0 y D1 y aumentar T01 y T23. Frente a P, B debe
aumentar T11 y reducir D11. Estos últimos dos signos también deben
cumplirse en las medianas agrupadas. Contar todas las asignaciones
fiables tras calibración, incluidos fallos del CRC. Sin voto por
empate o ausencia. Exigir 18 parejas estrictas adicionales por 176
previstas y cinco o más reinicios con más parejas estrictas de B.
Se mantienen todas las salvaguardas de REUSE, PROBE y SI, 768
inspecciones en ambos SF, 760/760 intervalos positivos de dos pasos
y ningún control alternativo mayor o igual a 0,25 en ninguna fase
de ninguno de los dos sondeos. Requerir íntegramente ambas rondas.

Solo si cumple todo, HOLD independiente de cuatro reinicios 2323,
inversión 0000 y 104 posiciones, ocho iniciales de calibración y
96 en B, paridades bajo las mismas expresiones. En cada reinicio
95 intervalos positivos de dos pasos en B, 12 bloques fijos de ocho
cubiertos por ≥1 aceptación estricta, racha de fallos ≤8 incluidos
ambos extremos y controles íntegros. Informar los siete intervalos
iniciales y la transición por separado. Sin HOLD si falla algún criterio.
