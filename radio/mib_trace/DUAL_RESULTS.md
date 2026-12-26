# ESP32-S3 · Cadencia nominal de 40 ms

[Protocolo](DUAL_PROTOCOL.md) · [Referencia de programación](SCHED_RESULTS.md)

## Qué cambió

La ruta rápida conserva 2 ms de margen de programación, la rejilla de 20 ms corregida por deriva, los requisitos de adquisición, ambos controles de CFI, hasta ocho llamadas del decodificador y validación CRC y UPER. Para cada máscara pública, el núcleo 0 evalúa CFI 3 mientras el núcleo 1 evalúa CFI 1 y 2. Los datos de cada hipótesis están separados. Se inicializan las tablas compartidas antes de delegar y se espera la finalización antes de leer resultados o liberar memoria. El respaldo secuencial se cuenta cuando el trabajador está ocupado. No se almacenan muestras ni campos de emisión.

En el ciclo ABCD, Astra propuso el reparto, Sol validó los criterios, Luna implementó el procesamiento paralelo y Sol revisó de forma independiente los resultados. La placa usó la imagen temporal dual.bin de solo recepción. Es una prueba de cadencia en barridos, no un ensayo de transmisión o conexión celular.

## Contraste sobre los mismos datos

Se recalcularon las máscaras completas con ambos métodos en 108 oportunidades, 54 en cada orden. Coincidieron todas. Hubo 107 positivos únicos con control vacío, 104 asignaciones ordinarias y 23 mensajes válidos. Cero errores, discrepancias o retornos a serie. El coste conjunto de las dos máscaras pasó de 20,605 a 14,342 ms por captura, un 30,39 % menos. La serie pair duplica trabajo y no se incluye en la prueba de cadencia. La lectura de SI ocurre antes de las máscaras.

## Cadencia activa

| Serie | Capturas | Dos pasos | Media ms | Máximo ms | Más de 40 ms | SIB1 válidos |
|---|---:|---:|---:|---:|---:|---:|
| A | 108 | 99/99 | 39,999869 | 40,0000125 | 2 | 14 |
| B | 108 | 99/99 | 39,999865 | 40,0000000 | 0 | 12 |
| Extensión W | 108 | 105/105 | 39,999869 | 40,0000000 | 0 | 0 |

**PASS de ritmo nominal A y B.** Se alcanzaron 25 capturas/s dentro de los barridos frente a 17,55 nominales en la referencia anterior. La medición usa los ciclos de 240 MHz inmediatamente antes del disparo, no un reloj externo. Las diferencias entre reinicios no cuentan. El límite estricto por intervalo falló en dos transiciones de A por tres ciclos (12,5 ns). La holgura mínima al entrar al programador fue 1,380 ms después de descontar la guarda. Se completaron 432 trabajos en las dos series con al menos 2.224 bytes libres de pila del trabajador.

La extensión programó tres barridos de 36 cerca de la vuelta del contador SFN. Se mantuvo la cadencia. Las 102 asignaciones agotaron ocho llamadas sin CRC válido, por lo que la prueba conjunta de mensajes no pasó. No se pudo contrastar hyperSFN. Los 105 intervalos de esa serie se informan aparte.

## Control adicional

Sol D verificó ocho reinicios con el mismo binario en orden NWWNWNNW. En N se obtuvieron 15 mensajes en 48 capturas (dos de cuatro reinicios). En W se obtuvieron diez en 144 capturas, todos en un solo reinicio. Cuatro comparaciones con cambio esperado de hyperSFN pertenecen a esa misma sesión. Los 184 intervalos fueron de dos pasos y ninguno superó 40 ms. Se descarta un fallo permanente en ambos modos. No se distingue el efecto de la fase, la espera y las condiciones de radio.

En las cuatro series sin duplicación se completaron 516 capturas, 487 intervalos de dos pasos y 51 mensajes SIB1 válidos. Esto incluye 485 intervalos de hasta 40 ms y dos que lo superaron por tres ciclos. La cadencia no demuestra recepción continua ni conectividad bidireccional. La imagen de ensayo se conserva por separado del firmware habitual.

## Reproducción

Usar la revisión y entorno de [la referencia original](FULL_RESULTS.md). Ejecutar rebuild_dual.ps1 con Repo y Stage nuevo. El generador aplica la instrumentación al monitor de difusión pública y reutiliza phy_worker.c. Conservar el nombre dual.bin. Los modos del colector son pair, a, b, wrap y check. Los comandos siguientes son de solo lectura.

~~~text
python -B audit_dual.py dual_pair.json dual_a.json dual_b.json dual_wrap.json dual_check.json
python -B report_dual.py
~~~

## Todos los reinicios

El mínimo y el máximo corresponden al tiempo entre disparos en cada barrido. La pila es el mínimo libre observado en bytes. Los métodos de inicio inmediato y dirigido figuran como N y W.

| Serie | Reinicio | Capturas | Enlaces | Dos pasos | >40 ms | Min ms | Media ms | Max ms | Asignaciones | UPER | Pila libre B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| pair | 1 | 12 | 11 | 0 | 11 | 59.99977083 | 59.99985417 | 59.99993333 | 11 | 0 | 2240 |
| pair | 2 | 12 | 11 | 0 | 11 | 59.99978750 | 59.99985417 | 59.99993750 | 12 | 3 | 2240 |
| pair | 3 | 12 | 11 | 0 | 11 | 59.99972917 | 59.99984659 | 59.99997083 | 12 | 1 | 2240 |
| pair | 4 | 12 | 11 | 0 | 11 | 59.99970833 | 61.81801212 | 79.99980833 | 12 | 1 | 2240 |
| pair | 5 | 12 | 11 | 0 | 11 | 59.99974583 | 59.99982462 | 59.99988333 | 12 | 0 | 2240 |
| pair | 6 | 12 | 11 | 0 | 11 | 59.99976250 | 59.99982500 | 59.99995417 | 12 | 5 | 2240 |
| pair | 7 | 12 | 11 | 0 | 11 | 59.99971667 | 59.99981856 | 59.99992500 | 12 | 5 | 2240 |
| pair | 8 | 12 | 11 | 0 | 11 | 59.99973333 | 59.99982500 | 59.99992083 | 11 | 0 | 2240 |
| pair | 9 | 12 | 11 | 0 | 11 | 59.99971250 | 59.99981023 | 59.99994167 | 10 | 8 | 2240 |
| a | 1 | 12 | 11 | 11 | 0 | 39.99978750 | 39.99987273 | 39.99997500 | 12 | 2 | 2240 |
| a | 2 | 12 | 11 | 11 | 1 | 39.99977083 | 39.99987879 | 40.00001250 | 11 | 5 | 2240 |
| a | 3 | 12 | 11 | 11 | 0 | 39.99975000 | 39.99986970 | 39.99998750 | 11 | 0 | 2224 |
| a | 4 | 12 | 11 | 11 | 0 | 39.99975000 | 39.99987424 | 39.99998750 | 12 | 0 | 2240 |
| a | 5 | 12 | 11 | 11 | 0 | 39.99975833 | 39.99986174 | 39.99996250 | 12 | 3 | 2240 |
| a | 6 | 12 | 11 | 11 | 0 | 39.99979583 | 39.99987500 | 39.99997500 | 9 | 2 | 2240 |
| a | 7 | 12 | 11 | 11 | 0 | 39.99978333 | 39.99985644 | 39.99990833 | 10 | 0 | 2240 |
| a | 8 | 12 | 11 | 11 | 1 | 39.99979583 | 39.99986326 | 40.00001250 | 10 | 0 | 2240 |
| a | 9 | 12 | 11 | 11 | 0 | 39.99981250 | 39.99987045 | 39.99994167 | 12 | 2 | 2240 |
| b | 1 | 12 | 11 | 11 | 0 | 39.99979583 | 39.99985833 | 39.99990833 | 11 | 0 | 2240 |
| b | 2 | 12 | 11 | 11 | 0 | 39.99978333 | 39.99986629 | 40.00000000 | 11 | 0 | 2240 |
| b | 3 | 12 | 11 | 11 | 0 | 39.99977500 | 39.99985379 | 39.99992083 | 11 | 3 | 2240 |
| b | 4 | 12 | 11 | 11 | 0 | 39.99974583 | 39.99984129 | 39.99994583 | 12 | 4 | 2240 |
| b | 5 | 12 | 11 | 11 | 0 | 39.99975000 | 39.99987955 | 39.99994167 | 10 | 0 | 2240 |
| b | 6 | 12 | 11 | 11 | 0 | 39.99979583 | 39.99987917 | 39.99998333 | 9 | 0 | 2240 |
| b | 7 | 12 | 11 | 11 | 0 | 39.99976250 | 39.99986288 | 39.99996667 | 12 | 1 | 2240 |
| b | 8 | 12 | 11 | 11 | 0 | 39.99977917 | 39.99987386 | 39.99999167 | 10 | 4 | 2224 |
| b | 9 | 12 | 11 | 11 | 0 | 39.99976667 | 39.99986818 | 39.99998750 | 12 | 0 | 2240 |
| wrap | 1 | 36 | 35 | 35 | 0 | 39.99976250 | 39.99987048 | 39.99997917 | 35 | 0 | 2240 |
| wrap | 2 | 36 | 35 | 35 | 0 | 39.99975000 | 39.99987333 | 40.00000000 | 35 | 0 | 2240 |
| wrap | 3 | 36 | 35 | 35 | 0 | 39.99972917 | 39.99986405 | 39.99996250 | 32 | 0 | 2240 |
| checkN | 1 | 12 | 11 | 11 | 0 | 39.99980000 | 39.99986591 | 39.99991667 | 12 | 0 | 2240 |
| checkW | 2 | 36 | 35 | 35 | 0 | 39.99975833 | 39.99988345 | 39.99998333 | 21 | 0 | 2240 |
| checkW | 3 | 36 | 35 | 35 | 0 | 39.99975000 | 39.99987571 | 39.99999583 | 33 | 10 | 2240 |
| checkN | 4 | 12 | 11 | 11 | 0 | 39.99976667 | 39.99987841 | 39.99996250 | 12 | 0 | 2240 |
| checkW | 5 | 36 | 35 | 35 | 0 | 39.99974583 | 39.99984310 | 39.99997917 | 12 | 0 | 2240 |
| checkN | 6 | 12 | 11 | 11 | 0 | 39.99979583 | 39.99988182 | 39.99998333 | 12 | 6 | 2240 |
| checkN | 7 | 12 | 11 | 11 | 0 | 39.99980833 | 39.99987652 | 40.00000000 | 11 | 9 | 2240 |
| checkW | 8 | 36 | 35 | 35 | 0 | 39.99977083 | 39.99986452 | 40.00000000 | 36 | 0 | 2240 |
