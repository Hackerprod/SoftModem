# ESP32-S3 · CFI y lectura de SIB1

## Decisión del ciclo ABCD

Astra propuso el contraste emparejado, Sol revisó el protocolo y Luna desarrolló los componentes de interpretación y contraste. Ver [criterios y enmiendas](FULL_PROTOCOL.md). La placa ejecutó una imagen de ensayo de recepción pasiva en lugar de la aplicación MicroCore. No se emitió radio ni se usaron credenciales. Solo se conservaron contadores y resultados de prueba, sin muestras, mensajes ni valores de campos reales.

**PCFICH directo — FAIL.** Con la misma posición y frecuencia se compararon A (normalización por par) y B (sin esa división). En full_mask A hubo 0/96 y 1/96 decisiones individuales, respectivamente. En full_mask B, 0/108 en ambas. Con ventanas de 4 hubo 1/24 en cada rama y luego 0/27. Con 12 hubo 1/8 en ambas y luego 3/9 frente a 0/9. En full_hyper A y B ambas ramas se abstuvieron en las 216 mediciones individuales. El control sintético por arranque sí pasó en ambas ramas con 9/9 a desplazamientos 0 y ±6, sin aceptaciones de los 15 negativos ni en los seis desplazamientos extremos ±135. No se relajó el umbral. No hay evidencia suficiente para atribuir el fallo a una causa física concreta.

**Inferencia de CFI por asignación pública — PASS de cobertura en este escenario.** Se contrastan 1, 2 y 3 sobre una misma captura SF5 con SI-RNTI. Se exige candidato único, sin errores, sin conflicto con la asignación ordinaria y sin candidato en el control que interpreta los mismos datos como SF6. Se descarta el resultado al terminar cada captura. El control comparte señal y decodificador. La medida es cobertura interna condicionada a la adquisición y oportunidad de SI. No es exactitud independiente, ni se ha comprobado en vivo con CFI 2 o 3. La inferencia se cuenta después de la ruta ordinaria, por lo que no se le atribuyen mejoras del transporte.

- Exploración full_mask A y B. 108/108 y 105/108 compatibles con CFI 1. Concordaron las 205 asignaciones ordinarias. Ocho detecciones adicionales, tres abstenciones, control vacío en 216. De las sesiones completas, 22 CRC y 22 interpretaciones, 11/16 comparaciones idénticas y cinco cambios limitados a nonCriticalExtension. Dos CRC adicionales solo constan en la máscara de A3 por pérdida del resumen. No es posible precisar retrospectivamente qué bits cambiaron.
- Confirmación full_hyper A y B. 9/9 reinicios completos en cada una. 102/108 y 108/108 con CFI 1, superiores al 90 % predefinido por serie. Seis abstenciones, 198 asignaciones ordinarias concordantes, doce inferencias sin asignación ordinaria y cero controles positivos. Se obtuvieron 12 y 9 SIB1 válidos, en tres y dos reinicios respectivamente. El resto tuvo cero CRC válidos pese a la detección de control. Las 16 comparaciones dentro de sesión fueron idénticas, sin vuelta prevista.
- Serie dirigida full_hyper_wrap. 309/324 inferencias CFI 1, 293 asignaciones, 0 controles positivos. PCFICH individual 0/324 en cada rama. Con cuatro mediciones se aceptaron 2/81 y 1/81 ventanas, con doce 8/27 y 2/27. El reinicio 8 solo alcanzó 27/36 inferencias. De 40 SIB1 con CRC, los 40 se interpretaron en cuatro reinicios (2, 17, 9 y 12 mensajes). Los 35 pares que cruzaron la vuelta prevista del SFN cambiaron únicamente los diez bits de hyperSFN-r13, con incremento de uno módulo 1024 (1, 16, 8 y 10 pares por reinicio). El par restante no cambió. La proyección procede del MIB y del tiempo de recepción corregido con el prefijo cíclico y periodo medido, con tolerancia inferior a 0,01 trama. No hay una segunda lectura independiente del SFN para cada mensaje.

**Sol D** verificó los 27 reinicios de full_hyper y reprodujo las pruebas con referencia. PASS para la identificación de hyperSFN y FAIL para estabilidad directa. En conjunto hubo 519/540 inferencias, 491 asignaciones ordinarias y 61 CRC interpretables en 9/27 reinicios. El siguiente diagnóstico útil es comparar por reinicio las medidas de referencia y calidad de demodulación entre asignación y CRC. Los contadores actuales no separan esos mecanismos.

## Interpretación y controles

El lector UPER recorre los nueve grupos de SIB1 y entrega eventos de estructura y valores al consumidor local. Incluye extensiones conocidas, listas, elecciones y contenido anidado con esquema. Separa alineación y relleno del transporte. El límite es 128 bytes. Los campos opacos sin esquema se leen como octetos. No se presupone compatibilidad con futuras extensiones ni se evalúa la coherencia de todas las políticas de red. No se compararon valores reales fuera de la placa.

El banco C aceptó 48 mensajes y rechazó 9.535 truncamientos y elecciones incorrectas. La comprobación de relleno detectó 36 alteraciones. La placa repite 48 positivos, truncamiento de un bit y elección incorrecta antes de la adquisición. En PC se contrastaron 96 mensajes y 5.466 eventos con pycrate. Otros 412 casos recorrieron las 206 reglas con extremos bajos y altos. Comparten esquema, hay contraste de implementación y no cobertura exhaustiva de combinaciones.

## Incidencias y reproducción

Se conservaron dos errores iniciales de arranque -12, tres fallos UART en nueve reinicios full_order, un piloto full_mask sin lectura de máscara por el recolector, el resumen incompleto A3 y un arranque fallido de full_hyper. Los pilotos no sustituyen sesiones. Se redujo el volumen serie, se separó el reinicio del inicio de lectura y se comprobó la presencia de contadores. Ver tabla. Un guion significa sin medida, no cero.

Base NoModem 961c3ac1c07193c6ed492eb3cc1704ffa9005651 y cabeceras heredadas srsRAN cc8f48a78464c4f1ac70201073279296caa827fd (AGPL). Esquema generado con pycrate 0.8.1, RRCLTE.py SHA-256 9af43d4db3f1c37aa8cfcf31ebfb40aedb3a72262369fe4a116b654adb394244 (LGPL 2.1+). Ver rebuild_full.ps1 con ESP-IDF 5.5.3, Repo fijado, Stage nuevo y Variant full_hyper. Los comandos de PC requieren MSVC y Python con pycrate. La auditoría estricta devuelve fallo ante series incompletas.

~~~text
cl /std:c11 /O2 test_sib.c && test_sib.exe
cl /std:c11 /O2 /LD sib_oracle.c /Fe:sib_oracle.dll
python -B cover_sib.py .\sib_oracle.dll
python -B audit_full.py full_hyper.bin full_hyper_a.json full_hyper_b.json full_hyper_wrap.json
~~~

## Registro por reinicio

El directo cuenta decisiones individuales aceptadas. En full_mask la inferencia se reconstruye de las máscaras. Los mensajes posteriores se comparan con el primero de cada reinicio, por lo que no son observaciones independientes.

| Serie | Reinicio | Estado | Intentos | Directo A/B | CFI 1 indirecto | Grants | CRC | UPER | Iguales/comparados | Solo hyper | Avance previsto correcto |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| full_hyper_a | 1 | complete | 12 | 0/0 | 11 | 11 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_a | 2 | complete | 12 | 0/0 | 11 | 11 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_a | 3 | complete | 12 | 0/0 | 12 | 12 | 7 | 7 | 6/6 | 0 | 0 |
| full_hyper_a | 4 | complete | 12 | 0/0 | 12 | 10 | 2 | 2 | 1/1 | 0 | 0 |
| full_hyper_a | 5 | complete | 12 | 0/0 | 8 | 5 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_a | 6 | complete | 12 | 0/0 | 12 | 11 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_a | 7 | complete | 12 | 0/0 | 12 | 12 | 3 | 3 | 2/2 | 0 | 0 |
| full_hyper_a | 8 | complete | 12 | 0/0 | 12 | 12 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_a | 9 | complete | 12 | 0/0 | 12 | 12 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_b | 1 | complete | 12 | 0/0 | 12 | 11 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_b | 2 | complete | 12 | 0/0 | 12 | 11 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_b | 3 | complete | 12 | 0/0 | 12 | 12 | 6 | 6 | 5/5 | 0 | 0 |
| full_hyper_b | 4 | complete | 12 | 0/0 | 12 | 11 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_b | 5 | complete | 12 | 0/0 | 12 | 12 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_b | 6 | complete | 12 | 0/0 | 12 | 11 | 3 | 3 | 2/2 | 0 | 0 |
| full_hyper_b | 7 | complete | 12 | 0/0 | 12 | 12 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_b | 8 | complete | 12 | 0/0 | 12 | 11 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_b | 9 | complete | 12 | 0/0 | 12 | 11 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_live | 1 | unexpected reset or receiver error | - | - | - | - | - | - | - | - | - |
| full_hyper_wrap | 1 | complete | 36 | 0/0 | 35 | 31 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_wrap | 2 | complete | 36 | 0/0 | 36 | 34 | 2 | 2 | 0/1 | 1 | 1 |
| full_hyper_wrap | 3 | complete | 36 | 0/0 | 36 | 36 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_wrap | 4 | complete | 36 | 0/0 | 31 | 30 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_wrap | 5 | complete | 36 | 0/0 | 36 | 35 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_wrap | 6 | complete | 36 | 0/0 | 36 | 35 | 17 | 17 | 0/16 | 16 | 16 |
| full_hyper_wrap | 7 | complete | 36 | 0/0 | 36 | 34 | 0 | 0 | 0/0 | 0 | 0 |
| full_hyper_wrap | 8 | complete | 36 | 0/0 | 27 | 24 | 9 | 9 | 0/8 | 8 | 8 |
| full_hyper_wrap | 9 | complete | 36 | 0/0 | 36 | 34 | 12 | 12 | 1/11 | 10 | 10 |
| full_mask_a | 1 | complete | 12 | 0/0 | 12 | 11 | 5 | 5 | 0/4 | - | - |
| full_mask_a | 2 | complete | 12 | 0/0 | 12 | 12 | 0 | 0 | 0/0 | - | - |
| full_mask_a | 3 | oversized UART record | - | - | - | - | - | - | - | - | - |
| full_mask_a | 4 | complete | 12 | 0/0 | 12 | 12 | 7 | 7 | 6/6 | - | - |
| full_mask_a | 5 | complete | 12 | 0/0 | 12 | 12 | 0 | 0 | 0/0 | - | - |
| full_mask_a | 6 | complete | 12 | 0/0 | 12 | 11 | 0 | 0 | 0/0 | - | - |
| full_mask_a | 7 | complete | 12 | 0/1 | 12 | 11 | 0 | 0 | 0/0 | - | - |
| full_mask_a | 8 | complete | 12 | 0/0 | 12 | 12 | 0 | 0 | 0/0 | - | - |
| full_mask_a | 9 | complete | 12 | 0/0 | 12 | 10 | 0 | 0 | 0/0 | - | - |
| full_mask_b | 1 | complete | 12 | 0/0 | 12 | 12 | 3 | 3 | 1/2 | - | - |
| full_mask_b | 2 | complete | 12 | 0/0 | 12 | 12 | 0 | 0 | 0/0 | - | - |
| full_mask_b | 3 | complete | 12 | 0/0 | 12 | 10 | 2 | 2 | 1/1 | - | - |
| full_mask_b | 4 | complete | 12 | 0/0 | 9 | 8 | 0 | 0 | 0/0 | - | - |
| full_mask_b | 5 | complete | 12 | 0/0 | 12 | 12 | 0 | 0 | 0/0 | - | - |
| full_mask_b | 6 | complete | 12 | 0/0 | 12 | 12 | 1 | 1 | 0/0 | - | - |
| full_mask_b | 7 | complete | 12 | 0/0 | 12 | 12 | 0 | 0 | 0/0 | - | - |
| full_mask_b | 8 | complete | 12 | 0/0 | 12 | 12 | 0 | 0 | 0/0 | - | - |
| full_mask_b | 9 | complete | 12 | 0/0 | 12 | 12 | 4 | 4 | 3/3 | - | - |
| full_mask_live | 1 | complete | 12 | 0/0 | - | 11 | 0 | 0 | 0/0 | - | - |
| full_mask_live | 2 | complete | 12 | 0/0 | - | 12 | 0 | 0 | 0/0 | - | - |
| full_mask_live | 3 | complete | 12 | 0/0 | - | 11 | 6 | 6 | 5/5 | - | - |
| full_mask_live | 4 | complete | 12 | 0/0 | - | 12 | 5 | 5 | 4/4 | - | - |
| full_mask_live | 5 | complete | 12 | 0/0 | - | 11 | 0 | 0 | 0/0 | - | - |
| full_mask_live | 6 | complete | 12 | 0/0 | - | 12 | 0 | 0 | 0/0 | - | - |
| full_mask_live | 7 | complete | 12 | 0/0 | - | 12 | 2 | 2 | 1/1 | - | - |
| full_mask_live | 8 | complete | 12 | 0/0 | - | 10 | 0 | 0 | 0/0 | - | - |
| full_mask_live | 9 | complete | 12 | 0/0 | - | 12 | 0 | 0 | 0/0 | - | - |
| full_mem_live | 1 | ERR init=-12 | - | - | - | - | - | - | - | - | - |
| full_order_a | 1 | oversized UART record | - | - | - | - | - | - | - | - | - |
| full_order_b | 1 | complete | 12 | 0/0 | - | 12 | 0 | 0 | 0/0 | - | - |
| full_order_b | 2 | complete | 0 | 0/0 | - | 0 | 0 | 0 | 0/0 | - | - |
| full_order_b | 3 | oversized UART record | - | - | - | - | - | - | - | - | - |
| full_order_live | 1 | complete | 0 | 0/0 | - | 0 | 0 | 0 | 0/0 | - | - |
| full_order_live | 2 | complete | 12 | 0/0 | - | 12 | 0 | 0 | 0/0 | - | - |
| full_order_live | 3 | complete | 12 | 0/0 | - | 11 | 0 | 0 | 0/0 | - | - |
| full_order_live | 4 | complete | 12 | 0/0 | - | 12 | 1 | 1 | 0/0 | - | - |
| full_order_live | 5 | Malformed TRACE counters | - | - | - | - | - | - | - | - | - |
| full_rx_live | 1 | ERR init=-12 | - | - | - | - | - | - | - | - | - |

## Comprobación posterior de los reinicios sin CRC

En las sesiones con al menos un CRC hubo 184 asignaciones en 204 oportunidades. En las 18 sesiones sin CRC hubo 307/336, repartidas en 62/72, 79/84 y 166/180. El contador timing_ok cubrió ambos conjuntos por completo. Hubo éxitos y fallos tanto con uno como con dos hits40. La ausencia de asignaciones y el número de confirmaciones MIB no separan los resultados. La agrupación usa el desenlace y es descriptiva. No demuestra precisión de tiempo ni validez independiente de cada asignación.

Se restauró la partición de aplicación de MicroCore con verificación de lectura y se comprobaron sus nueve módulos cargados. La huella de la salva GPS no cambió.
