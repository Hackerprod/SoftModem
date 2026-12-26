# TRUTH · Estado del contraste de signos

**Integridad FAIL, 0 de 8 verificables.** Se completaron ocho arranques
con la autoprueba inicial CHECK correcta. Los ocho dieron el mismo error
de cierre de TR1. El lector rechaza el cierre antes de conservar el dato
que distingue un error interno de una autoprueba propia de TR1. En
consecuencia no hay medidas utilizables de signos, pilotos, dispersión
ni tiempos de esta serie. La ausencia de informes aceptados no permite
concluir nada sobre la recepción de esos ocho intentos. Ninguna
observación sustituye estas. [Protocolo anterior al ensayo](TRUTH_PROTOCOL.md).

| Reinicio | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Fase inicial | 0 | 2 | 0 | 2 | 0 | 2 | 0 | 2 |
| Segundos hasta cierre del lector | 9,03 | 10,18 | 8,53 | 8,90 | 9,62 | 8,63 | 8,93 | 8,91 |
| TR1 utilizables | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Qué se comprobó por separado

- Sol D comprobó que la ruta de enlace descendente es idéntica a
  SCRATCH, con las mediciones agregadas en el receptor. Revisó las
  funciones originales y la huella del ejecutable. El firmware
  `truth.bin` tiene SHA-256
  `AD6AD37DC7116F6275F913879AB9F64A30F0F1066FC3B6CD97DDF1B5E2DEB08C`.
- La prueba del PC compiló las funciones de extracción, orden de bits
  y suma de las dos lecturas. Pasaron los 250 casos de longitud y
  fase. El control interno asimétrico debe dar dos discrepancias, dos
  ceros y nueve discrepancias tras desplazar la referencia. Sol D
  reprodujo esas cifras. Estos controles no demuestran un resultado
  en la placa.
- Se verificó por dos implementaciones el número de apariciones de los
  296 bits útiles en las configuraciones de las series anteriores. Las
  posiciones 0 a 767 pertenecen a la primera mitad, 768 a 1.247 al
  comienzo de la segunda y 1.248 a 1.631 al tramo final. Son posiciones
  de componentes, no de mensajes o símbolos completos.

| Fase | RV | Iniciales | Intermedias | Finales | Bits vistos una vez | Bits vistos dos veces |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 277 | 271 | 25 | 19 | 277 |
| 2 | 2 | 277 | 19 | 178 | 118 | 178 |
| 4 | 3 | 296 | 48 | 248 | 0 | 296 |
| 6 | 1 | 110 | 241 | 0 | 241 | 55 |

La repetición difiere con la fase. El contraste a igual fase se mantiene
para evitar confundir esta diferencia con la calidad de la estimación.

## Hipótesis de medición

El desensamblado exige alineación de ocho bytes en el estado de TR1 y
el desplazamiento es 7.896. El estado de 296 bytes cabe exactamente en
el espacio de 8.192. Esto no garantiza que el comienzo de la reserva
dinámica cumpla la alineación. Sol D verificó el código de asignación
del SDK y respaldó esta hipótesis sin darla por demostrada. El siguiente
diagnóstico debe separar el estado de la reserva, el cierre y la
autoprueba. No deben registrarse direcciones ni muestras.

El control de Monogoto no mostró eventos ni bytes durante el intervalo.
Se mantuvo la recepción exclusivamente pasiva de difusión pública.

~~~powershell
python -B truth_layout_test.py $Stage truth
python -B truth_reader_test.py
python -B truth_metrics.py --self-test
python -B truth_metrics.py truth.json
~~~

El último comando conserva el código de salida 2 por el fallo de
integridad. El lector de la serie operó con seis pruebas previas y
posteriormente se amplió la cobertura en el archivo de pruebas.

Sol D sí pudo auditar los sondeos anteriores al cierre. Los 32
sondeos previos de los ocho intentos fueron correctos, con 18 detecciones
fuertes compatibles y ningún veto básico. Se distinguen de la cobertura
de las sesiones completas. La huella SHA-256 de truth.json es
`167FCA15F4A7B6BC9B4DBDB988CDC4FAE93636E00C1CB68B0D8BBD3D01328629`.
