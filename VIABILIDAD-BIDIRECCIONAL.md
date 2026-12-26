# Viabilidad del enlace LTE bidireccional en ESP32-S3

**Dictamen documental.** Hay evidencia para continuar una evaluación de laboratorio. SKYNET aún no ha demostrado registro y datos bidireccionales por radio en la placa ni entrega HTTPS por ese enlace. Prescindir de un módem celular adicional en el dispositivo es compatible con depender de una estación externa y un núcleo de red en el banco.

## Alcance de la referencia

[NoModem, revisión c47d28d](https://github.com/jonathanmuller/NoModem/tree/c47d28d62d4e1b0a96826e987c8fd857d81acecb) informa [24/24 ejecuciones](../NoModem/README.md#L144-L146) con SoftSIM, IP del operador y tráfico DNS, UDP y TCP. El acceso fue siempre por una celda de laboratorio conectada al núcleo comercial. La cifra no acredita servicio en una estación pública ni una reproducción por SKYNET.

Los [perfiles de conexión](../NoModem/docs/getting-started.md#L75-L81) son B1 de 10 MHz y B7 de 20 MHz experimental. Ambos requieren dos puertos, prefijo normal y PHICH normal con Ng igual a 1. La [interfaz de sockets](../NoModem/docs/sockets.md#L99-L107) se limita a una celda de 10 MHz, IPv4 y MTU de 80 bytes. La duración indicada ronda 60 segundos o 20 paquetes ascendentes. El proyecto considera TLS demasiado lento para uso práctico.

## Decisión por etapa en SKYNET

| Etapa | Evidencia y decisión |
|---|---|
| Perfil y autenticación | La [SoftSIM de Monogoto](https://docs.monogoto.io/getting-started/sim-cards/softsim) aporta el perfil de abonado. Las [10/10 altas locales](registro/README.md) usaron un Open5GS configurado con datos coincidentes. Queda pendiente la aceptación por el operador. |
| Registro virtual | El [VPS](laboratorio/RESULTADO-VPS.md) acreditó un alta de srsUE y tres respuestas de ping. En otra [VM aislada](registro/README.md), el cliente propio logró 50/50 altas con diez reinicios. La estación y la radio estaban simuladas y Linux transportó los datos. Son pruebas distintas. |
| Placa y aplicación | El [NAS en placa](registro/placa_nas/README.md) superó 27 comprobaciones sobre una transcripción ficticia. En tres arranques, el [control HTTPS](prueba_https/README.md) bloqueó la operación sin sesión y hubo cero intentos HTTP. El HTTP 200 correspondió al equipo de desarrollo. Falta demostrar entrega desde la placa. |
| Decodificación | El [banco IQ a MIB](radio/microcore_rx/passive_long/pbch_offline/iq_known/README.md) cumplió 12/12 casos en PC con inicio y CFO conocidos, uno o dos puertos y FFT portátil. Hubo nueve discrepancias en segmentos visitados y cinco en la traza posterior al retorno. Ninguna alteró el resultado. Falta validar adquisición ciega y cuatro puertos en esa cadena. |
| Recepción física | La [serie pasiva](radio/microcore_rx/passive_long/REPORT.md) adquirió 3/4 veces y confirmó PBCH en 0/3 sesiones al segundo 180. Las 112 [combinaciones ARM](radio/microcore_rx/passive_long/diagnostic/arms.csv) con confirmación estricta, cruzadas con los [registros originales](radio/microcore_rx/passive_long/logs/) por sesión, segundo, plan y predictor, dieron 50 PRB y **cuatro puertos** (92, 12 y 8 en las sesiones 02, 03 y 04). Representan 48 ventanas distintas y comparten muestras. Coincide el ancho de 10 MHz, pero los puertos difieren de ambos perfiles de conexión. Esto impide trasladar directamente el resultado de referencia y deja abierta la viabilidad física. |

## Bandas y transmisión

Según la [tabla 5.5-1 de ETSI TS 136 101](https://www.etsi.org/deliver/etsi_ts/136100_136199/136101/14.15.00_60/ts_136101v141500p.pdf#page=41), B66 comprende 1710–1780 MHz ascendentes y 2110–2200 descendentes. B2 comprende 1850–1910 y 1930–1990 MHz respectivamente. **2165 MHz por sí sola no identifica red, banda única ni par ascendente.**

B2 sigue siendo una hipótesis. El [issue 11](https://github.com/jonathanmuller/NoModem/issues/11) aporta únicamente recepción en B2. El [valor WINDOW 0/4 a 1885 MHz](radio/MATRIZ.md) ni acredita ni descarta transmisión. El intervalo de intentos por software de 100 a 6000 MHz y el límite del escáner tampoco miden potencia, calidad o cobertura real de transmisión.

## Decisión para la red pública

No está justificado contar hoy con servicio móvil autónomo para el producto. La [guía actual de NoModem](https://github.com/jonathanmuller/NoModem/blob/main/docs/getting-started.md) distingue lectura de celdas con cuatro puertos de conexión con dos. Los puertos son lógicos de la estación y no indican que el dispositivo necesite cuatro antenas. No hay un par de subida y bajada acreditado en esta placa para una celda pública compatible con el perfil, ni una ruta de datos LTE integrada con el cliente propio. [Monogoto](https://docs.monogoto.io/getting-started/sim-cards/softsim) documenta soporte para módems celulares certificados. No se ha verificado soporte específico para este prototipo en la red visitada. El perfil comprado y la aceptación del equipo son cuestiones distintas.

La primera decisión técnica depende de demostrar que la estación recibe de manera fiable lo que envía esta placa bajo condiciones controladas y compatibles. Sin acceso a un banco de radio externo, la bidireccionalidad física de este prototipo queda sin verificar. La evidencia actual no permite declarar una imposibilidad del silicio.

## Qué cambiaría el dictamen

Para acreditar bidireccionalidad se necesitaría un banco externo autorizado y aislado con perfil compatible documentado, evidencia independiente de recepción del ascendente por la estación, registro del cliente de la placa confirmado por el núcleo, IP y tráfico en ambos sentidos sin ruta alternativa. Para acreditar el objetivo de SKYNET faltaría además un recibo HTTPS correlacionado con la sesión del operador y continuidad o recuperación repetible ante pérdidas. Cada conclusión quedaría limitada al entorno y perfil ensayados.
