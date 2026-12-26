# COAST · Inicio de lectura, pilotos y dispersión tras ecualizar

[Observaciones que motivan el ensayo](PACED_TIME.md) · [Contrato instrumental](COAST_WIRE.md) · [Base de recepción](PACED_PROTOCOL.md) · [Ventana](MIDPOINT_PROTOCOL.md) · [Métricas](TWIN_PHASE.md)

## Hipótesis física

Cuando el detector de prefijo cíclico deja de dar una corrección,
la lectura original vuelve al inicio nominal. Si eso contribuye a la
degradación, reutilizar el último desplazamiento observado en el
mismo reinicio debería mejorar simultáneamente la coherencia de los
pilotos, la dispersión de magnitud después de ecualizar y la tasa de
SIB1 válidos. La referencia del prefijo podría simplemente ser más
fácil de detectar durante los intervalos de mejor señal. Para separar
estos efectos se hacen dos lecturas de la **misma captura real**.
En PACED hubo 83 fallos de W en 324 asignaciones sin detección y
6 en 217 con detección. Los datos históricos solo generan la hipótesis.

Astra A propuso el contraste y Sol B lo validó antes de implementarlo.
Ensayo de diagnóstico exclusivamente receptor en ESP32-S3 sobre
difusión pública, sin emisión, datos privados, registro o credenciales.
No guardar muestras, identificadores, ubicación, índices de celdas ni
mensajes. Las pruebas de integridad del PC no son observaciones de
campo. Conservar la instalación de MicroCore y las salvas de GPS.

## Intervención y cegamiento de la decisión

* Mantener PH0–7 de PACED. Para cada posición PH8–103 tomar una
  captura física y leerla dos veces de forma aislada. En A, usar el
  inicio del detector o el nominal si no detecta. En B, únicamente
  cuando no detecta, sumar al nominal la última corrección firmada
  realmente detectada desde PH8 si la hay y si no se programó
  identidad. No extrapolar. No acumular las correcciones. Ni los
  aciertos ni las asignaciones intervienen en la actualización. Una
  corrección cero es un antecedente válido. En todas las demás
  situaciones B toma el mismo inicio que A.
* Mantener el mismo ajuste de frecuencia, la misma muestra base,
  el mismo método de ecualización, cuantización y **la misma regla
  de peso W** para las dos rutas. Cada ruta estima su canal en
  su propio inicio. La fijación de W es exploratoria. No se da
  por confirmada la superioridad de W sobre U. Mantener la rejilla
  de 120 ms, sin combinación entre posiciones después de PH7. Los
  extremos de los dos inicios deben caber en 0..364 sin recortar.
* Orden preestablecido y control de identidad de [COAST_WIRE](COAST_WIRE.md).
  Cada sesión incluye 16 identidades programadas y 80 comparaciones.
  Entre estas últimas puede haber inicios iguales naturales por
  detección, falta de antecedente o desplazamiento previo cero.
  Conservarlas en el calendario y distinguir los cambios efectivos.
  Para cada una de las ocho celdas de fase, paridad y orden exigir al
  menos una doble asignación de confianza tanto en identidades
  programadas como en comparaciones. Sin intervención efectiva no se
  puede atribuir un efecto al desplazamiento.
* Mantener los controles internos, el aislamiento entre lecturas,
  los CRC, los filtros de máscara y CFI, el acuerdo de bytes cuando
  corresponde y las comprobaciones de estructura con relleno del
  contrato. Exigir que la clase de reserva de las asignaciones
  permanezca fija a partir de PH8, ligada a la última observable de
  calibración. Durante la calibración se admite pasar de temporal a
  propia una vez. Jamás volver de propia a temporal. Una posición sin
  asignaciones no informa de la clase. El informe detallado FULL/HYP
  sigue describiendo A. Las comprobaciones de B se hacen en placa.
  Ninguna etiqueta, ni siquiera de fallo, puede cambiar con el orden
  si los inicios coinciden.

## Integridad antes de evaluar

Congelar antes del primer reinicio la imagen, protocolo, generadores,
lector, pruebas, archivos comunes y controles previos. Verificar la
imagen, símbolos y clases de memoria, ejecutar las pruebas del PC
con Python normal y optimizado, C de 32 y 64 bits y comprobación de
memoria. Comprobar en la placa la imagen cargada y registrar todos
los intentos. Para las exclusiones se reservan los 84 prefijos previos
de 96 posiciones y los 34 barridos de 104 incluidos los vetados.
Se rechaza la reutilización incluso entre controles y serie nueva.

Referencias previas, SHA-256

~~~text
COAST_WIRE.md E590692985ABC4BA055FA3258A3533FB382C2EF784ABB350F9EF87F4D8AEC8A7
paced.bin 1CA4C386D05BE07B0C8C1EC9D39FE505EF97C99A7D70B35995C8D8C51ED3104D
pacedcheck.json E166765902B18FA3EA97602745332224BD6FD75B9FFD81C54086773920AB21ED
paced_a.json A3B82B732108042644027922728E07C943DE7DAA2220BAD1210B94158F8155B1
paced_b.json A1AA032EFBFDE849B49395B13CCB2E7D56B68B0E67A57CE4BFA5466C80FFAEEB
~~~

Una sola oportunidad por reinicio, sin reintentos, sin recuperación
desde una copia parcial. Exigir ambas rondas completas, 208 Y1 y
96 C1 con sus cierres, contador, orden, vínculo de ambas copias y
CRC. Mantener todos los sondeos previos, controles por subtrama,
103 transiciones del plan y los 5.356 intervalos acumulados, sin
esconder un fallo en una sola ruta. No sustituir sesiones.

1. Dos controles en coastcheck.json con modos 23 e inversión 00.
   Solo abrir las series tras pasar ambos controles íntegros.
2. Cuatro reinicios en coast_a.json con modos 2323 e inversión 0011.
3. Cuatro en coast_b.json con modos 2323 e inversión 1100 incluso
   si el primer bloque da saldo negativo o algún veto. Mantener la
   imagen y el plan. No incorporar los controles en el resultado.

## Resultados y límites de interpretación

En cada sesión informar primero el calendario completo. En las
80 comparaciones por sesión contar 11, 10, 01 y 00 en orden A y B.
Una asignación ausente no aporta un positivo. Desglosar tanto los
resultados de CRC con estructura válida como la matriz de asignación
en ambas, solo A, solo B y ninguna. Separar asignaciones dobles de
geometría igual y distinta, identidad programada, igualdad natural,
cambios efectivos y casos sin antecedente. La diferencia primaria
es 01 menos 10 sobre 640, incluyendo las ausencias en el denominador.
Las 128 identidades programadas se informan aparte.

Solo decidir repetibilidad con 8/8 reinicios íntegros y el mismo signo
estricto en al menos 5/8 reinicios, ambos bloques, ambos modos, los
cuatro cruces de bloque y modo, ambos órdenes y las cuatro fases.
Informar por separado la magnitud de 67/640. Un veto impide ambas
conclusiones formales. Se conservan los reinicios admitidos como
descripción con sus denominadores reales. Ningún éxito al final puede
compensar un fallo de integridad.

En asignaciones dobles con geometría igual calcular T01, T23 y T11 de
pilotos y D0, D1 y D11 de magnitudes tras ecualizar, antes de ponderar.
L = (n0 D0 + n1 D1)/(n0 + n1) sin redondeo intermedio, con el número
de componentes real de cada mitad. No es EVM contra símbolos conocidos.
Una ausencia carece de calidad. Comparar B menos A por pares, sin
seleccionar solo aciertos. Dar las medianas y el signo en cambios
efectivos, por resultado, sesión, fase y RV, orden, paridad, distancia
a la referencia, signo de la corrección y cuarto cronológico de
24 índices. Comparar también posiciones i e i+48 con idéntica fase,
paridad y orden en cada sesión, incluidos los fallos. Separar los
cambios en la recepción de la selección de casos con asignación.
La calidad por decisión describe la asociación y no prueba la causa.

Una lectura cada 120 ms observa 96 de 286 ocasiones separadas por
40 ms en el tramo de diagnóstico. No demuestra continuidad a 40 ms,
ni transmisión, ni conexión de datos. Mantener intactos los criterios
de continuidad, incluidos los 9.600.000 ciclos de reloj por intervalo.
Los índices cercanos están correlacionados, por lo que se conservan
los resultados por sesión y las diferencias entre bloques.

## Antigüedad de la referencia y comparaciones por estratos

Antes de medir se separan cuatro grupos según el número de intervalos
desde el último prefijo detectado. Son franjas descriptivas, sin
cambiar la política de conservación. A modo de contexto, los 255
prefijos con antecedente de las siete sesiones PACED admitidas
produjeron estas distancias al reaparecer. Se incluyen detecciones
consecutivas. La unidad de error absoluto es la muestra a 15,36 MHz.

| Intervalos | n | Sesiones | Menor / igual / mayor error al conservar | Error medio conservando | Error medio nominal |
|---|---:|---:|---:|---:|---:|
| 1 | 136 | 6 | 100 / 5 / 31 | 4,257 | 14,507 |
| 2–3 | 72 | 7 | 58 / 5 / 9 | 4,361 | 18,111 |
| 4–7 | 35 | 7 | 27 / 1 / 7 | 4,429 | 20,943 |
| 8 o más | 12 | 5 | 9 / 0 / 3 | 7,417 | 14,667 |

El promedio de esta tabla pondera por observación. PACED_TIME pondera
por sesión. El error frente al inicio al reaparecer no mide el error
dentro del hueco. En COAST se observa el contenido de esos huecos con
las dos lecturas, sin conocer a priori su verdadero inicio.

Para distinguir aciertos y fallos dentro de una ruta se comparan todas
las combinaciones acierto-fallo del mismo reinicio, fase, paridad,
orden y geometría. Asignar 1 si la coherencia es mayor o la dispersión
menor en el acierto, 0,5 si empatan y 0 en el caso contrario. Promediar
por estrato, luego por reinicio. Si no hay ambos resultados en un
estrato, se informa como no comparable. Esta medida describe la
separación y no se emplea para decidir la aceptación de un bloque.
