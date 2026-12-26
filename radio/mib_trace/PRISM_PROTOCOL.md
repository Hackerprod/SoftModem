# PRISM · Pilotos y símbolos ecualizados antes de la asignación

[Motivo y exclusiones anteriores](BUOY_RESULTS.md) · [Diseño anterior](BUOY_PROTOCOL.md) · [Contraste de decisión](FOCAL_PROTOCOL.md) · [Medidas de los datos](QUALITY_PROTOCOL.md)

## Pregunta previa

En BUOY faltaban pilotos y símbolos del bloque de datos precisamente
cuando la decisión de control no produjo una asignación. ¿En esas
ocasiones se pierde coherencia de las referencias de los cuatro grupos
de elementos que llevan el formato de control, aumenta la dispersión de
los símbolos ecualizados o cambia principalmente la correlación con las
palabras válidas? Observar los cuatro indicadores antes de condicionar
el análisis a haber recibido una asignación. Los desenlaces son los
originales del receptor, sin realimentación de ninguna medida nueva.

Astra propuso la extensión y Sol B aprobó el plan con condiciones de
rango, ceros, protección de memoria y diagnóstico. Solo difusión
pública recibida en el ESP32-S3. Sin credenciales, registro en redes,
transmisiones, capturas privadas, almacenamiento de símbolos,
identificadores, ubicación o contenido. Preservar MicroCore y la salva
del GPS. Los ensayos de PC comprueban el instrumento, sin mezclarlos
con las observaciones físicas.

## Magnitudes en cada ruta

En pcfich_from_grid de la llamada primaria SF5 bajo FOCAL_SYMBOL
observar PH8..103. Excluir sondeos, calibración, barridos y toda otra
llamada. Solo la configuración de cuatro puertos ya usada. Referencia
de estructura de PCFICH y pilotos en
[TS 36.211, secciones 6.7 y 6.10.1](https://www.etsi.org/deliver/etsi_ts/136200_136299/136211/16.08.00_60/ts_136211v160800p.pdf#page=124).
Las métricas siguientes son definiciones locales.

* D es 1 − (Σ|x|)²/(32 Σx²), sobre las 32 componentes reales de los
  16 símbolos a la salida de la ecualización normalizada, tras cambiar
  signos. Mide variación de magnitudes. Puede ser pequeña con signos
  equivocados. No equivale al error vectorial frente a una referencia
  transmitida. D de control se distingue de D0, D1, D11 y L de datos.
* C es |Σconj(a)b|/√(Σ|a|² Σ|b|²) sobre 16 pares de estimaciones
  complejas de referencia, cuatro por cada grupo REG. Para r de 0 a 3,
  rb = ks[4r]/12 por división entera, j = 2rb. Tomar H[j], H[j+1] del
  mismo puerto en cada H de hp0, hp1, g_h2 y g_h3. Exigir 16 posiciones
  válidas y cuatro PRB distintos. Ninguna pareja cruza la continua entre
  los bloques 24 y 25. Se mide el entorno de cada REG, sin suponer que
  incluye todos los pilotos de la interpolación. Esta coherencia en
  frecuencia es distinta de la predicción temporal T11 de los datos.
* Preservar el CFI seleccionado, empate, mérito y margen de BUOY.
  Redondear C y D a diezmilésimas, luego (126v+5000)/10000 entero.
  Máximo error de cuantización aproximado 0,00402 por medida.
  C 0..126. D 0..122 por la cota 31/32. Código 127 solo para energía
  exactamente cero de un vector completo de C o de las 32 entradas de D.
  Detectar ceros e inválidos sin confundir subdesbordamiento o valores
  no finitos con cero. D127 exige empate, CFI 1, mérito y margen cero.
  Una medida indefinida se declara aparte sin imputar. Un solo par
  nulo con vectores de energía positiva es una observación legítima.

## Contrato del registro

En los 1152 bytes de anchors tras terminar la búsqueda caben las
192 lecturas de seis bytes. Mantener la protección de BUOY y el borrado.
Orden de bits desde el menos significativo, little endian.

| Bits | Campo |
|---|---|
| 0..1 | CFI de 1 a 3 |
| 2 | Empate exacto |
| 3 | Válido obligatorio |
| 4..18 | Mérito firmado en complemento a dos, −10000 a 10000 |
| 19..33 | Margen de 0 a 20000 |
| 34..40 | D |
| 41..47 | C |

F1 en dos rondas de 16, versiones 5 y 133 exclusivamente. Cabecera
previa de 8 bytes con enlace CRC32 a tres cuerpos C1 de la misma ronda,
12 lecturas por grupo en orden lógico AB y CRC32 de los 80 primeros
bytes. 84 bytes por paquete en 112 caracteres base64. Mantener el
nombre F1 y la clave focal. Exigir mismo valor de los seis bytes en
ambas rondas y entre rutas que comparten inicio, incluso sin asignación.
Mantener la concordancia con el formato usado cuando hay asignación.
Conservar todos los vetos de FOCAL, COAST, TIDE y BUOY. Sin cambio de
algoritmos, programación ni umbrales.

Solo si falla la calibración PH0..7, informar la primera clase de
verificación fallida en su orden original, sin cambiar sus evaluaciones.
Usar los ocho primeros bytes de twin_storage.reserved, con código
separado si únicamente falla el cierre. Emitir la clase de PH i en byte
64 de C1 de índice 16+i. Cero obligatorio en reinicios válidos. En el
diagnóstico excluido exigir ronda, cabecera, índice, ambas copias, CRC,
cierre fallido y código técnico 10 concordante en 2i. Sin recuperar el
voto, sustituir sesiones, inferir una causa física ni reclasificar los
dos cierres antiguos.

## Registro y análisis fijados antes de medir

1. En PC validar el empaquetado, límites, integridad, datos no finitos,
   medidas indefinidas y resultados en magnitudes conocidas, préstamo,
   limpieza y exclusiones, incluidas corrupciones con CRC recalculado.
   Comprobar imagen exclusivamente receptora y vincular su huella.
   Verificar las reservas previas de 103 prefijos y 53 barridos, con
   las exclusiones conservadas.
2. prismcheck con modos 23 e inversiones 00. Exigir 2/2 controles
   íntegros antes de prism_a con 2323/0011 y después prism_b con
   2323/1100 incluso si falla A. Mismo binario y misma placa, sin
   reposiciones. Mantener la verificación de todas las filas y los
   cuatro sondeos. Separar por reinicio ocho calibraciones, 16
   identidades y 80 comparaciones. Las copias no añaden observaciones.
3. Comparar por ruta y reinicio mediana de aciertos menos mediana de
   ausencias con candidato único discrepante en cada estrato común
   de fase, orden y paridad. C, D, mérito y margen por separado.
   Promediar con el mismo peso los estratos comunes y luego los
   reinicios con soporte. Declarar cuántas observaciones carecen de
   contraparte. Repetir añadiendo detección de prefijo. Separar máscara
   vacía, única coincidente y múltiple. Los empates permanecen visibles.
4. Para acierto menos agotamiento añadir geometría y RV al estrato y
   las medidas de datos T01, T23, T11, D0, D1, D11 y L. Conservar los
   contrastes anteriores entre reinicios del mismo modo, hasta 12
   pares por ruta y sensibilidad añadiendo el cuarto temporal. Entre
   rutas usar B menos A en el mismo instante con cambio de inicio.
   Contar concordancia de signo de C con T11 y de D con L en igual
   geometría con doble asignación, incluidos empates y las cuatro
   combinaciones de acierto. Comparar i con i+48 y desglosar por fase.
   Fase y RV están ligadas y el modo cambia entre reinicios. No aislar
   una causa a partir de asociaciones.
5. Solo 8/8 reinicios admitidos, medidas completas y ausencias con
   candidato único discrepante en al menos dos de ellos, sin ausencias
   de candidato único coincidente, permitirían evaluar un contraste
   posterior de la selección. Una máscara no acredita recuperación.
   La cobertura es de 96/286 instantes a 120 ms en 11,4 s tras calibrar.
   Sin afirmar continuidad a 40 ms. Sol D revisará registros, resultados,
   procedencia y límites de forma independiente.
