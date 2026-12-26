# Adquisición SF0 por candidato y por ventana

[Plan previo](plan.json) · [Respuestas y eventos](ensayos.json) · [Firmware de la placa](bin/cell_scan.bin) · [SHA-256](SHA256SUMS)

Cada orden comienza tras un reinicio y alterna tres barridos A con tres B. Hay 12 fases por barrido sobre un periodo de 10 ms. B desplaza el inicio 425 µs. Los dos barridos reciben muestras distintas y A siempre precede a B. El contraste es descriptivo y no permite atribuir diferencias exclusivamente al desplazamiento.

En cada raíz que supera el filtro inicial de sincronización primaria, el receptor procesa por separado los candidatos que ya tenía en su lista. Aplica los mismos criterios de refinamiento e identificación que al conjunto. Cuenta una pérdida interna cuando algún candidato individual cumple todos los criterios de SF0, pero ningún ganador de raíz los cumple. No cambia la selección usada para decodificar. No examina picos omitidos por el buscador inicial, ni hipótesis secundarias descartadas dentro de un candidato.

La prueba se limita a recepción. No carga la SoftSIM ni transmite. Las consultas de eventos a Monogoto cubren desde el inicio hasta el final de cada orden y se solapan.

Para reproducir, aplicar el contenido de `overlay` a NoModem en la revisión `c47d28d62d4e1b0a96826e987c8fd857d81acecb`. Compilar `apps/cell_scan` con ESP-IDF 5.5.3 para ESP32-S3. En UART0 a 115200, esperar READY y enviar la orden de cada registro con fin de línea LF.

## Resultado en placa

| Serie | Capturas | Fallos | PSS | Individual SF0 | Pérdida interna | Raíz SF0 | Aceptadas | ms | Periodos omitidos |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Objetivo A | 144 | 0 | 30 | 0 | 0 | 0 | 0 | 31209 | 2892 |
| Objetivo B | 144 | 0 | 27 | 0 | 0 | 0 | 0 | 30376 | 2886 |
| Control A | 72 | 0 | 15 | 0 | 0 | 0 | 0 | 15139 | 1346 |
| Control B | 72 | 0 | 15 | 0 | 0 | 0 | 0 | 15222 | 1546 |

Las columnas numéricas siguen el orden de los campos A y B. La duración suma milisegundos enteros por iteración. Los periodos omitidos son intervalos de 10 ms entre capturas programadas, atribuidos a la iteración que sigue al salto. No equivalen a fallos de captura. El procesamiento impide observar tramas consecutivas en esta búsqueda.

Los cuatro primeros registros son las sintonías objetivo. El sexto registro se cortó durante la lectura serie y se conservó como parcial. Para los controles se usaron el quinto y el séptimo, tras repetir el sexto con acumulación hasta fin de línea.

De 288 capturas objetivo, 57 superaron el filtro PSS, 56 presentaron máximo SSS no nulo y 46 de esos 56 quedaron por debajo de 0,40. En 19 de 56 falló la relación entre el mejor y el segundo máximo. Los motivos se solapan. No hubo pérdidas internas observables ni adquisición con la ventana desplazada. No se llegó a intentar la lectura del MIB. Los controles también dieron picos PSS, por lo que no se atribuyen los picos aislados a una celda confirmada.

Monogoto devolvió cero eventos en las siete consultas. Línea activa, sin registro ni sesión de datos y cero bytes en 24 horas. Se verificaron el firmware instalado y la tabla de particiones. Se mantuvo la copia del GPS.
