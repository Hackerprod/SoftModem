# STEP · Por qué dos capturas de calibración se separaron 120 ms

26 de diciembre de 2026 · [Protocolo](STEP_PROTOCOL.md) · [Resultados anteriores](EARLY_RESULTS.md) · [Lector](step_host.py) · [Auditor](step_audit.py)

**Se identificó la condición que produjo el código 2 en esta serie.**
En ambos casos el calendario avanzó seis unidades en lugar de dos.
El intervalo medido fue positivo y coincidió con ese salto. En otro
reinicio faltaron asignaciones pese a conservar el calendario previsto.
Los dos problemas pueden aparecer por separado.

## Qué cambió

Astra identificó que la imagen instalada ya emitía por USB el paso
y la diferencia de marcas temporales. Sol B aprobó conservar los
errores y leer el resto de la salida. Luna implementó un lector
diagnóstico independiente y su auditor. Antes de medir, `esptool verify_flash`
confirmó que la aplicación en la placa coincidía con `early.bin`.
La comprobación es independiente del mensaje de arranque `CHECK ok=1`. Se mantuvieron los ajustes de radio,
el decodificador y los criterios originales. No se reescribió la placa.

La lectura de EARLY se interrumpía en el PC si el primer cierre C1
declaraba errores. En STEP el lector conserva ese cierre y continúa
hasta recibir los datos de tiempo en Y1. Esto permitió analizar
errores reales de la placa sin contar las sesiones vetadas como
ensayos válidos de eficacia.

## Resultado primario

Se completaron los cuatro reinicios previstos, sin reposición. Fueron
evaluables las **32/32 posiciones** de calibración, incluidas las cuatro
inicializaciones PH0. De las 28 transiciones, 26 tuvieron el paso de
40 ms previsto y dos dieron un salto a 120 ms. Todas las diferencias
temporales entre capturas consecutivas fueron positivas. La clase
registrada coincidió con el predicado en las 32 posiciones.

| Reinicio | Modo e inversión | Estados de paso PH0 a PH7 | Código 2 | Cierres C1 / F1 / Y1 |
|---|---|---|---|---|
| S1 | 2 · 0 | 0 2 2 6 2 6 2 2 | PH3 y PH5 | 4 / 4 / 0 |
| S2 | 3 · 0 | 0 2 2 2 2 2 2 2 | Ninguno | 0 / 0 / 0 |
| S3 | 2 · 1 | 0 2 2 2 2 2 2 2 | Ninguno | 0 / 0 / 0 |
| S4 | 3 · 1 | 0 2 2 2 2 2 2 2 | Ninguno | 0 / 0 / 0 |

| Punto de S1 | Paso previsto → real | Ciclos medidos | Tiempo a 240 MHz |
|---|---|---:|---:|
| PH3 | 2 → 6 | 28.799.903 | 119,99960 ms |
| PH5 | 2 → 6 | 28.799.882 | 119,99951 ms |
| PH8, ya fuera de la calibración | 6 → 2 | 9.599.966 | 39,99986 ms |

Los cuatro incrementos del contador de error de C1 en S1 son compatibles con la
bandera global y los tres pasos anómalos. F1 hereda el contador C1.
La cifra 4/4/0 no indica ocho fallos separados. En S1, PH8 lleva
también el indicador de error técnico y se excluye de la cobertura.
El primer control fallido de esta serie solo se emplea para
diagnóstico. Las marcas temporales de EARLY S2 siguen ausentes.
No se ha reconstruido ese episodio anterior.

### Cómo se produce el salto

En el código generado de la aplicación, `projected_at` calcula el
primer instante disponible con 2 ms de margen. El programador ajusta
la elección a la fase requerida. En calibración, el siguiente punto
compatible tras perder el de 40 ms llega 80 ms después. El incremento
queda guardado en `row->step`. En cambio, `row->dt` procede de las
marcas del receptor. La regla de `coast_source` rechaza un paso
distinto de dos aunque las marcas sean crecientes.

Como comprobación aparte, se reconstruyó la diferencia de instantes
programados sumando al intervalo medido el cambio del desplazamiento
entre captura y objetivo. En PH3 y PH5 el resultado fue exactamente
28.799.906 ciclos en ambos casos. Las dos mediciones son
coherentes con un cambio del instante elegido. En PH8 la primera
medición posterior acortó el intervalo respecto del plan. S1 terminó
con 594 unidades transcurridas, frente a las 590 del calendario
nominal y de los otros tres reinicios.

Los saltos PH3 y PH5 siguieron a lecturas que agotaron el decodificador.
Hubo también 16 transiciones normales tras ese mismo desenlace.
La telemetría actual no conserva por posición el instante de entrada
al programador ni el coste de cada etapa. No se puede atribuir el
retraso a una función concreta, a una interrupción o al reloj físico.

## Cobertura y prefijo

La doble asignación indica que ambos recorridos disponían de datos
para la lectura. El denominador excluye únicamente posiciones con
error técnico y se presenta junto al total previsto. No mide mensajes
aceptados ni estabilidad del enlace.

| Reinicio | Identidades con doble asignación / evaluables | Identidades vetadas / previstas | Contrastes con doble asignación / previstos | Grupos de identidad vacíos |
|---|---|---|---|---|
| S1 | 12/15 | 1/16 | 78/80 | 0 |
| S2 | 5/16 | 0/16 | 55/80 | 3 |
| S3 | 14/16 | 0/16 | 76/80 | 0 |
| S4 | 14/16 | 0/16 | 72/80 | 0 |

De las 63 identidades evaluables, hubo asignación doble en 41 de 58
sin detección del prefijo y 4 de 5 con detección. La muestra con
prefijo es demasiado pequeña para atribuirle un efecto. En S2 los tres
grupos vacíos se produjeron sin saltos de calendario. Los cambios de
asignación no prueban pérdida de señal ni son una medida de dispersión.

La tabla anterior agrupa por fase, orden y paridad. Al separar además
la detección del prefijo, los grupos observados sin doble asignación
válida fueron los siguientes. Cada denominador cuenta grupos observados,
no posiciones. Se consideró la paridad del estimador, separada de la
mitad del calendario.

| Reinicio | Identidades sin cobertura | Contrastes sin cobertura | Contrastes asignados sin prefijo | Con prefijo |
|---|---:|---:|---:|---:|
| S1 | 0/9 | 0/10 | 76/78 | 2/2 |
| S2 | 4/9 | 1/10 | 54/78 | 1/2 |
| S3 | 0/10 | 0/14 | 68/72 | 8/8 |
| S4 | 1/9 | 0/12 | 68/76 | 4/4 |

En S2 el grupo de contraste vacío correspondió a fase 6, orden BA,
paridad 0 y detección del prefijo.

En cada casilla de la matriz de identidades se muestra la posición de control y la posición con
tratamiento previsto, en ese orden. Un 1 indica asignación doble, un
0 indica ausencia y ? corresponde al veto técnico. La letra P señala
detección del prefijo. Una ausencia no confirma que se aplicara
la corrección. AB y BA son los órdenes de procesamiento y el número
indica la paridad. Los dos tratamientos de una celda caen en momentos
diferentes y no se pueden interpretar como réplicas simultáneas.

| Reinicio | Fase | AB 0 | AB 1 | BA 0 | BA 1 |
|---|---|---|---|---|---|
| S1 | 0 | ?/1 | 1/1 | 1/0 | 1P/1 |
| S1 | 4 | 1/0 | 1/1 | 1/1 | 1/0 |
| S2 | 2 | 1/0 | 0/0 | 0/0 | 1/0 |
| S2 | 6 | 1/0 | 1/0 | 0P/0 | 1/0 |
| S3 | 0 | 0/1 | 1/0 | 1/1 | 1/1 |
| S3 | 4 | 1/1P | 1P/1 | 1/1 | 1/1 |
| S4 | 2 | 1/1 | 1/1 | 1/1 | 1/1 |
| S4 | 6 | 0/1P | 1/1 | 1/1 | 1/0 |

## Verificación y límites

Se recibieron 384/384 paquetes C1, 128/128 F1 y 832/832 Y1. Se
cotejaron ambas copias de cada grupo, versiones, índices, CRC y
vínculos. Los cuatro barridos son distintos y no coinciden con
las 112 secuencias de 96 posiciones y 62 de 104 reservadas antes
de la prueba. El archivo original de EARLY conserva sus dos vetos.

**Sol D dio PASS al diagnóstico y la integridad.** Un verificador
independiente del auditor de Luna comprobó los 1.344 paquetes,
incluidos 384 enlaces C1 con Y1 y 128 de F1 con C1. Confirmó el
resultado primario, las exclusiones y los recuentos de cobertura.
El veto de S1 sigue vigente. La eficacia de EARLY continúa sin evaluar.

La imagen y las dependencias mantienen la [procedencia de EARLY](EARLY_RESULTS.md).
Los registros de la placa son locales. El SHA-256 de stepcheck.json es
`1c609941ff9b6b4e137f55fd1ec7adf893bd4c3f54253e13f6ab6768e0ef0089`.
Las pruebas del lector verificaron en RAM el drenaje tras un cierre con
error. Se comprobaron por separado 24 combinaciones temporales y se
rechazaron 33 casos incoherentes. Estos controles de software no se
incluyen en los cuatro reinicios físicos.

~~~powershell
python -B -m unittest step_host_test step_audit_test
python -B step_audit.py stepcheck.json
~~~

La primera orden incluye un contraste local con earlycheck.json.
La segunda requiere el registro diagnóstico original. Ninguna abre
el puerto de la placa.

La prueba fue de recepción pasiva de difusión pública. La consulta a
Monogoto durante la ventana de prueba devolvió cero eventos y no había
sesión de datos. No se probó transmisión ni se evaluó una conexión
bidireccional. Para localizar la causa de un salto sería útil medir el
margen restante al entrar al programador y el tiempo del procesamiento
anterior en cada posición de calibración.
