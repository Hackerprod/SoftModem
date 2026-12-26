# Cobertura documental de recepción LTE

**Ya existe un [banco de IQ sintética a MIB con inicio conocido](pbch_offline/iq_known/README.md).** La cobertura completa con adquisición ciega y la FFT del ESP32-S3 sigue pendiente. El inventario original se conserva debajo para distinguir la evidencia previa de esta ampliación.

## Ampliación del banco en PC

El [protocolo](pbch_offline/iq_known/protocol.json) fijó doce casos nuevos antes de medir. Ocho mensajes válidos y cuatro controles negativos dieron las decisiones previstas. Sol D reprodujo los doce casos y verificó las huellas, el paso de valores float32 y la comparación con NumPy. Se detectaron diferencias numéricas dentro de tolerancia desde el remuestreo. El Viterbi C difirió del óptimo exacto en 9 de los 36 segmentos visitados y en 5 de los 12 observados solo después del retorno. Todos esos candidatos se rechazaron y ninguna decisión cambió. [Resultados por etapa](pbch_offline/iq_known/report.json).

Se conocen tiempo, identidad de celda y desplazamiento de frecuencia. La FFT es portátil, con canal sintético y uno o dos puertos. Este resultado no explica la pérdida de continuidad física y no vuelve a probar el caso 1093 del conjunto anterior.

## Inventario original previo a la ampliación

## Ejecuciones históricas documentadas

| Etapa y evidencia | Alcance y límite |
|---|---|
| Sincronización en placa. [Diagnóstico](../../placa_rx/evidencia/diagnostico.txt), [recuento](../../placa_rx/RESULTADOS.md) y [diseño](../../placa_rx/README.md) | Una ejecución SELFTEST con 30 señales sintéticas y 10 controles de ruido. La línea final indica `cases=30 wrong=0 phantoms=0`. Hubo desfase entre comandos y respuestas. No mide PBCH. |
| CFI en placa. [Banco](../../banco_cfi/README.md) y [observaciones](../../banco_cfi/ensayos.json) | IQ sintética de dos símbolos OFDM. CFI 1 a 3 correctos a 0 y ±6 muestras, ninguno a ±135. Sensibilidad al inicio en ese banco de CFI. No se puede trasladar ese umbral a PBCH. |
| SSS en PC. [Control](diagnostic/sss_control.py), [resultados](diagnostic/sss_results.json) y [procedencia](../passive_validation/PROVENANCE.md) | Seis funciones de srsRAN 4G frente a Python. Acuerdo en 504 PCI por SF0 y SF5, 1008 secuencias y 5040 negativos distinguidos. Solo generación. El checkout parcial no incluye el decodificador PBCH. |
| Seguimiento. [Comparación SSS](../RECOVERY.md) y [simulación del reloj](simulation.json) | Dos rutas del detector coincidieron en decisiones sobre 54 vectores. Las 16 simulaciones de reloj usan referencias ideales con y sin hueco. No validan la estimación física de esas referencias. |
| PBCH desde grilla. [Ecualización](pbch_offline/equalization/README.md), [cola C](pbch_offline/REPORT.md) y [referencia exacta](pbch_offline/reference/REPORT.md) | Los mismos 1936 casos. Posiciones 48/48/72/72, 929280 valores exactos frente al control matricial y los originales, 7744 filas de puntuación reproducidas y decisiones sin cambios. Canales constantes y puertos conocidos, grilla del PCI del receptor incluso en negativos. Se omiten sincronización, FFT, estimación CRS y selección ciega de rama. |
| Serie pasiva ABBA. [Informe](REPORT.md), [evaluador](evaluate.py) y [diagnóstico de la misma serie](diagnostic/REPORT.md) | Cuatro intentos, tres adquiridos, 108 ventanas, ninguna confirmación a 180 s. De 1728 evaluaciones sobre 864 bloques, 368 rechazos coinciden con inicios fuera de 0 a 640. En 931 de 1360 llamadas no consta CRC válido. No se sabe si llegaron al CRC ni qué etapa física falló. |

**Acuerdo y corrección.** El caso 1093 fue un falso positivo compartido. Con PCI 364 y Gold de 365, ambos decodificadores aceptaron el segmento 2 antes del 3 inyectado. Por tanto, 1935 de 1936 casos cumplen la expectativa. Una lectura utilizable aislada no acredita coherencia. La [confirmación de ventana](protocol.md) exige al menos dos lecturas válidas, progresión SFN entre bloques, configuración admitida, tantos CRC como válidas, confirmación del firmware y cero negativos efectivos o errores. El banco aislado por bloque no prueba esa regla.

## Código disponible sin atribuirle otra ejecución

- [synth.c de NoModem](../../placa_sss_latencia/overlay/apps/cell_scan/main/synth.c) sintetiza PSS y SSS de una celda FDD con prefijo normal, ruido y CFO. Su presencia no acredita la versión exacta usada en el SELFTEST ni genera un MIB.
- [test_prefix.c](../test_prefix.c) comprueba signo, retardo fraccionario, componente continua y límites del prefijo. [test_adapt.c](../test_adapt.c), [test_tracking.py](../test_tracking.py) y [test_recovery.py](../test_recovery.py) cubren aspectos del seguimiento. No se contabilizan ejecuciones a partir de instrucciones o aserciones en el código.

## Banco necesario para cerrar la brecha

1. Fijar antes de medir vectores IQ de difusión con verdad conocida, bloques vecinos y SFN, PCI, puertos, anchos, ruido, canal, desplazamiento temporal, CFO y deriva controlados. Incluir silencio, PCI equivocado, CRC alterado y progresión SFN incompatible.
2. Entregar exactamente las mismas muestras al receptor completo y a una referencia independiente con PBCH. Sellar versiones, parámetros, semillas y huellas. Separar inicio conocido de adquisición ciega.
3. Comparar por bloque inicio, frecuencia, FFT, CRS, canal, posiciones, rama, 480 valores, segmento, palabra, CRC, MIB y coherencia entre bloques. Conservar rechazos, empates y etapas no observables. Localizar la primera divergencia y variar un factor por vez antes de atribuir causalidad. El banco controlado por sí solo no determina la causa de las pérdidas históricas.
