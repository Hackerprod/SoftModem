# SEVEN · Renovación de los pilotos de datos en el símbolo 7

[Desglose de las pérdidas pendientes](SEVEN_BASELINE.md) · [Criterios de TIDE](TIDE_PROTOCOL.md) · [Instrumento anterior](PRISM_PROTOCOL.md) · [Pilotos de evaluación](SPAN_RESULTS.md)

## Hipótesis y cambio único

La predicción de los puertos 0 y 1 que llega a s11 se apoya en los
pilotos iniciales y la renovación de s4. Si parte de la pérdida de
lecturas con asignación se debe al envejecimiento de ese canal, una
observación posterior en la misma rejilla puede mejorar la predicción
de s11 y la lectura del bloque. También podría añadir ruido. No se da
por hecho que un cambio de coherencia o dispersión implique más
decodificaciones correctas.

En la notación de este ensayo, con prefijo normal, s7 es el primer
símbolo del segundo slot. Las referencias de los puertos 0 y 1 tienen
las mismas posiciones en frecuencia en s0 y s7. Se usa la secuencia
que corresponde al slot de s7. El mapa se comprueba en
[3GPP TS 36.211, 6.10.1.1 y 6.10.1.2, figura 6.10.1.2-1](https://www.etsi.org/deliver/etsi_ts/136200_136299/136211/16.08.00_60/ts_136211v160800p.pdf#page=146).
El promedio que se contrasta es una hipótesis local.

* Ambas rutas aplican W y el inicio B de PRISM, incluida la regla
  de retener el último desplazamiento de un prefijo detectado en
  los huecos desde PH8, sin usar un prefijo futuro. La detección
  original y la aplicación de su desplazamiento son independientes.
  Se alterna el orden de las rutas. Mismas muestras, control, CFO,
  RV, posiciones de captura y ponderación W.
* A mantiene el canal anterior. B mezcla en partes iguales cada
  estimación compleja vigente de los puertos 0 y 1 y el piloto
  desmodulado de s7 del mismo índice dentro de la asignación.
  Se mide T01 y el ángulo con la predicción previa. Los datos de
  s7 conservan sus coeficientes. Los pares actualizados y la potencia
  asociada se usan por primera vez en s8. Sigue vigente la
  renovación de los puertos 2 y 3 de s8. Se mantienen intactos los
  pilotos de s11 para evaluar la predicción.
* No se cambia la selección de CFI ni se admite un candidato a
  partir de una máscara. Se conserva la aceptación original, incluidos
  el CRC, el análisis de estructura y las comprobaciones del prefijo
  del mensaje. Las ausencias de asignación cuentan como cero aciertos.

## Verificación y exclusiones

Astra propuso el contraste y Sol B aprobó el diseño condicionado a
las comprobaciones previas. Luna implementa y Sol D valida de forma
independiente. Solo recepción de información de difusión pública.
Sin transmisiones, registro celular, credenciales, contenido guardado,
identificadores, ubicación, muestras o símbolos retenidos. No modificar
MicroCore ni la salva del GPS. Verificar imagen, ELF, símbolos de
radio, configuración de recepción, espacio de trabajo, limpieza,
rutas de salida y contrato en PC antes de medir. Los ensayos del
instrumento en PC no se usan como observaciones de recepción.

Una huella local y un recuento cotejan las dos rutas hasta el fin
de s7. No se exportan. Los dos recorridos deben coincidir en
asignación, origen de memoria cuando procede, inicio, geometría, RV,
decisión de control, máscaras, indicadores de control, T01, T23 y D0.
El firmware rechaza una diferencia previa a la intervención. Exigir
independencia de estado entre recorridos y comprobar ambos órdenes,
renovación omitida o doble, falta de asignación, datos no finitos,
cambio numéricamente nulo, límites de la ventana y coincidencia en
las identidades. Un cambio de estimación puede coincidir con la misma
decisión y las mismas medidas redondeadas.

* Y1 conserva su formato. C1 versiones 4 y 132, F1 versiones 6 y
  134 con CRC y enlaces a tres C1 de su ronda. Exigir ambas copias
  y orden. Los registros solo contienen métricas y diagnósticos.
  Mantener las clases de calibración en el byte 64 de C1, índices
  16 a 23. En los índices 24 a 47 ese byte lleva cuatro estados
  de B, dos bits cada uno, empezando por los menos significativos.
  La posición k de la pareja j describe PH = 8 + 4(j−24) + k.
* Estado 0 sin asignación, 1 control con asignación, 2 tratamiento
  ejecutado sin cambio numérico y 3 tratamiento con cambio efectivo.
  Solo en comparaciones con estado 3 pueden diferir los campos
  posteriores a la intervención. Verificar también la igualdad del
  mensaje en toda doble aceptación. En identidades o sin cambio,
  exigir igualdad de los resultados y de los bloques si hay asignación.
  No imputar métricas de datos donde falta asignación.
* Revalidar los archivos previos incluidos los vetos de PRISM.
  La reserva previa es de 110 prefijos de 96 posiciones y 60 barridos
  de 104 posiciones. No sustituir fallos ni repetir una serie con
  otra etiqueta. Preservar los dos controles y todos los intentos.

## Calendario y reglas de decisión

1. Dos controles técnicos 23 con inversiones 00. Solo abrir las dos
   series si pasan 2/2. Serie A, modos 2323 e inversiones 0011. Serie B,
   modos 2323 e inversiones 1100, aunque A tenga vetos. Mismo binario
   y placa verificados. Cuatro sondeos por reinicio. Mantener el veto
   por integridad, señal de referencia, memoria, geometría o calendario.
2. PH0 a PH7 de calibración sin intervención. PH8 a PH103 cada
   120 ms. Con j = parte entera de (PH−8)/2, reservar j múltiplo
   de seis para identidad sin desplazamiento heredado. Ambas rutas
   tratadas si (j ≥ 24) XOR inversión y ambas de control en caso
   contrario. Ocho identidades de cada tipo. En las demás posiciones
   A es control y B recibe la intervención con el mismo inicio
   efectivo que A. Mantener en cada celda de identidad, orden, fase
   y paridad el mínimo de una asignación doble entre dos identidades
   o diez comparaciones programadas.
3. La unidad de decisión es el reinicio. Solo con ocho de ocho
   admisibles emitir dictamen de repetibilidad y magnitud, por separado.
   Son 640 comparaciones y 128 identidades fuera del contraste.
   Las cuentas 11, 10, 01 y 00 son respectivamente ambas aceptadas,
   solo A, solo B y ninguna. El saldo es 01 menos 10. Mantener el
   [criterio de TIDE](TIDE_PROTOCOL.md) de signo estricto común en
   al menos cinco de ocho reinicios y en ambos bloques, ambos modos,
   sus cuatro cruces, ambos órdenes y las cuatro fases. Magnitud
   absoluta de al menos 67/640. Los resultados de una serie vetada
   son descriptivos. Ante falta de evidencia conservar el control.
4. Separar la decisión de lectura de la de calidad. Sobre asignación
   común cuantificar cambios B menos A de T11, D1, D11 y L, incluidos
   los dobles agotamientos. T01, T23 y D0 deben coincidir. L pondera
   D0 y D1 por sus números de componentes sin redondeo intermedio.
   D11 está incluido en D1. Analizar cambios por fase, orden, paridad,
   prefijo y edad, reinicio, cuarto, desenlace y pares i con i+48.
   Comparar aciertos y agotamientos por ruta en iguales estratos
   de fase, RV, orden, paridad y geometría. Contrastar sesiones de
   igual modo y declarar la falta de contrapartes. Informar la primera
   pérdida, recuperación o censura, última oportunidad y rachas.
5. El modo y la fase fijan RV. No se atribuirá una causa aislada a
   la fase. Los 96 puntos suponen 96/286 oportunidades en 11,4 s.
   Esta prueba no basta para acreditar recepción sostenida cada 40 ms
   ni un enlace de datos bidireccional.
