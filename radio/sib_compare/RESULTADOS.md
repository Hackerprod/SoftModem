# Comparación física en ESP32-S3

La ruta A usa la selección de sib21 basada en NoModem. B combina el selector normalizado de MicroCore con el decodificador de difusión de NoModem. No se requirieron credenciales ni se intentó acceder a la red.

## Adquisición sobre las mismas muestras

Se analizaron 432 ráfagas únicas con 57 picos PSS. El número de SSS fuertes fue 1 para A y 6 para B. Cada una seleccionó una referencia en cuatro de seis sesiones. Las selecciones coincidieron en tres sesiones, sin verificar la identidad de la celda. Una sesión fue exclusiva de cada selector y otra quedó sin selección. B seleccionó por SF0 directo las cuatro veces. La vía de consenso SF5 no se validó físicamente.

| Sesión | Orden | Desplazamiento kHz | Edad A / B en ms | Sondas A / B | Intentos PBCH A / B |
|---|---|---:|---|---|---|
| 1 | AB | 0 | 5741 / 6146 | 2 / 1 | 6 / 6 |
| 2 | BA | +40 | 1716 / 7780 | 2 / 2 | 6 / 6 |
| 3 | BA | 0 | 1777 / 1363 | 2 / 2 | 6 / 6 |
| 4 | AB | +40 | — / 6451 | — / 2 | 0 / 6 |
| 5 | AB | 0 | 2786 / — | 2 / — | 6 / 0 |
| 6 | BA | +40 | — / — | — / — | 0 / 0 |

Se hicieron dos sondas por referencia. Los tiempos se midieron al comenzar las sondas. El procesamiento posterior fue secuencial, con oportunidades diferentes. Ninguna ruta consiguió CRC válido en sus 24 oportunidades.

## Lectura inmediata y diferida

Con barridos independientes, ambas seleccionaron referencia en 2/4 intentos. En los dos casos con referencia, la edad al programar PBCH fue de 789 y 1269 ms con parada inmediata, frente a 8789 y 10309 ms al completar el barrido. Ambas registraron 0/12 CRC. La lectura inmediata todavía incluye el procesamiento de la señal y las sondas.

## Ajuste temporal sobre las mismas muestras PBCH

Se usó el selector B inmediato y se compararon dos formas de preparar la misma entrada del decodificador. NM usa el ajuste de NoModem y MC adapta la rama 2 de MicroCore. Se alternó el orden dentro de cada sesión, empezando con NM. No se guardaron muestras. Las diferencias incluyen el origen temporal, el ajuste por prefijo cíclico y el tratamiento de la frecuencia residual.

| Serie | Sesiones con referencia | Oportunidades comunes | CRC válido NM | CRC válido MC | Doble MIB |
|---|---:|---:|---:|---:|---:|
| Inicial | 3/4 | 18 | 0 | 2 | 0 |
| Réplica 1 | 4/4 | 24 | 0 | 4 | 0 |
| Réplica 2 | 1/4 | 6 | 0 | 0 | 0 |
| Total | 8/12 | 48 | 0 | 6 | 0 |

Los seis CRC con campos válidos se repartieron entre seis sesiones. No se pueden sumar para confirmar el MIB. La diferencia es descriptiva. Las oportunidades dentro de una sesión no son independientes.

## Ventana ampliada con el ajuste MC

Solo uno de cuatro barridos seleccionó una referencia. Se completaron las 24 oportunidades y ambas sondas independientes de esa sesión fueron positivas. Únicamente la oportunidad 8 pasó el CRC y la comprobación de campos. Los otros tres barridos completaron las 72 ráfagas sin seleccionar una referencia. Este resultado muestra que el acierto puede aparecer después de seis oportunidades. No demuestra una mejora respecto a la serie dual.

## Límite observado

En las cuatro pruebas y sus réplicas se completaron 30 comandos. No hubo dos MIB coherentes dentro de una misma sesión. Por ello no se ejecutó ninguna evaluación física de CFI ni se intentó analizar SIB1. Los contadores no permiten determinar si las lecturas aisladas corresponden a una misma celda entre sesiones, ni explicar su falta de continuidad. No se demostró comunicación bidireccional.

El siguiente contraste útil es comprobar, con indicadores agregados por oportunidad, si el inicio estimado por prefijo cíclico sigue siendo estable antes y después de un CRC válido, y si la estimación de frecuencia residual sigue siendo consistente. Debe conservarse el mismo criterio de doble confirmación.

Sol D validó la integridad documental y aritmética de las cuatro imágenes y los seis JSON. El objetivo físico quedó pendiente. Tras los ensayos se verificó la restauración de la imagen de MicroCore en flash y se recargaron los nueve módulos. La huella del respaldo GPS permaneció intacta.
