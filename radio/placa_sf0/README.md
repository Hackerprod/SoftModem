# Recepción LTE con referencia exclusiva SF0 en el ESP32-S3

La primera serie no permitió comparar los tres predictores. En las ocho órdenes completas a 2165,000 y 2165,020 MHz, incluidas las repeticiones, ninguna de las 648 ráfagas dio una referencia SF0 válida. El decodificador MIB no llegó a ejecutarse en las órdenes con respuesta. Se desconoce el resultado de la sexta orden, sin respuesta en 95 s.

Las primeras seis órdenes y los dos controles se definieron de antemano. La novena repite la sexta. Las demás son exploratorias. Los guiones indican datos ausentes.

Orden | Comando | Ráfagas | PSS | Pico PSS | Pico SSS | Coincidencias | Eventos
---|---|---|---|---|---|---|---
1 | mib 2165000 5 | 60 | 14 | 0.7012 | 0.3583 | 0 | 0
2 | mib 2165020 5 | 60 | 11 | 0.5950 | 0.4280 | 0 | 0
3 | mib 2165020 7 | 84 | 14 | 0.7351 | 0.4813 | 0 | 0
4 | mib 2165000 7 | 84 | 15 | 0.6357 | 0.4297 | 0 | 0
5 | mib 2165000 6 | 72 | 11 | 0.7011 | 0.4245 | 0 | 0
6 | mib 2165020 6 | — | — | — | — | — | 0
7 | mib 2164900 4 | 48 | 7 | 0.5682 | 0.1444 | 0 | 0
8 | mib 2165100 4 | 48 | 12 | 0.6231 | 0.1369 | 0 | 0
9 | mib 2165020 6 | 72 | 16 | 0.7139 | 0.5109 | 0 | 0
10 | mib 2165000 9 | 108 | 18 | 0.7797 | 0.4782 | 0 | 0
11 | mib 2165020 9 | 108 | 16 | 0.7610 | 0.5412 | 0 | 0
12 | mib 1935020 5 | 60 | 8 | 0.5160 | 0.2895 | 0 | 0
13 | mib 2149020 5 | 60 | 13 | 0.6697 | 0.5205 | 0 | 0
14 | mib 2181020 5 | 60 | 7 | 0.6716 | 0.4352 | 0 | 0

## Qué se midió

El ESP32-S3 escucha la difusión pública de LTE. Selecciona la mejor coincidencia PSS/SSS antes de exigir SF0 y utiliza una rejilla de 10 ms. Cada orden parte de un reinicio. Las dos sintonías cercanas son ajustes del receptor y no prueban que existan dos celdas distintas.

Los tres predictores comparten muestras y corrección de frecuencia. A resta 2100 ciclos del procesador a la predicción nominal. B usa la predicción nominal sin esa resta. C usa la última referencia SF0 disponible antes de la captura, sin esa resta. La correlación de sincronización no mide potencia recibida. Un CRC válido aislado tampoco demuestra sincronización mantenida.

[Plan previo](plan.json) y [salida serie con consultas a Monogoto](ensayos.json). El criterio por predictor exige tres órdenes satisfactorias repartidas entre ambas sintonías, con al menos 12 referencias de 16 y dos pares coherentes entre bloques distintos por orden. Los controles de frecuencia y de desplazamiento de una trama deben quedar sin confirmaciones. Los recuentos de eventos del operador son acumulados desde el inicio, no se suman.

## Reproducción

Aplica `overlay` a NoModem en la revisión `c47d28d62d4e1b0a96826e987c8fd857d81acecb`. Compila `apps/cell_scan` con ESP-IDF 5.5.3 para ESP32-S3. El [binario](bin/cell_scan.bin) contiene solo la aplicación. La serie usa UART a 115200 baudios, espera `READY` y envía la orden de cada registro terminada en LF. [Sumas SHA-256](SHA256SUMS).

La prueba no transmite, no carga el perfil comercial y no establece una sesión de datos. El registro y el transporte IP siguen pendientes.

Las tres variantes usan refinamiento por prefijo cíclico sin ajuste fino CRS. La variante A conserva el descuento temporal anterior, sin reproducir todo el decodificador histórico.

## Segundo ciclo de diagnóstico

[Plan](diagnostico/plan.json) y [respuestas](diagnostico/ensayos.json). Para reconstruir el [firmware instalado](diagnostico/cell_scan.bin), sustituye el app_main.c del overlay por [esta versión](diagnostico/app_main.c). Se verificaron el binario de la placa y la tabla de particiones por lectura. Se preservó la salva GPS.

En las tres órdenes a 2165,020 MHz se recibieron 216 ráfagas. El contador raw_total incluye todas. De ellas, 40 superaron el primer filtro de PSS y 38 dieron un máximo SSS no nulo. De esos 38, 28 no alcanzaron 0,40 y 12 no alcanzaron la relación de 1,8 frente a la segunda hipótesis. Los motivos se superponen. Ningún ganador por raíz cumplió todos los filtros de SF0. La selección global entre raíces no ocultó ninguna SF0 válida en esta muestra. No se examinaron los candidatos descartados dentro de cada raíz. El control a 2165,100 MHz tampoco produjo coincidencias.

En ambos ciclos hubo 0 adquisiciones en 864 ráfagas de las dos sintonías principales con respuesta. Son barridos de búsqueda en distintas fases. La cifra 53/56 de [contraste_sf5](../contraste_sf5/README.md) describe observaciones dirigidas a una subtrama ya localizada e incluye otras sintonías. Los denominadores son distintos. El siguiente contraste útil es estudiar la selección interna por raíz y la cobertura temporal de las ventanas de adquisición.

Monogoto devolvió cero eventos durante los ensayos. La línea seguía activa, sin registro, sin sesión en go.mono y con cero bytes en 24 horas. No se puso a prueba la aceptación del perfil por el operador.
