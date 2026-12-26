# SoftModem · Progreso del ESP32-S3 hasta SEVEN

26 de diciembre de 2026 · [Índice técnico](PILOTOS-RECEPCION.md) · [Último ensayo](SEVEN_RESULTS.md) · [Datos por grupo](SEVEN_QUALITY.md)

**El receptor ya extrae información de difusión LTE en la propia placa.
La lectura sostenida de SIB1 aún se interrumpe. No hay registro
celular real ni intercambio de datos con el servidor por la SoftSIM.**

## Qué está demostrado

| Etapa | Evidencia | Pendiente |
|---|---|---|
| Sincronización y MIB | Se validaron señales de sincronización y el [MIB en PBCH](../../HITO-RECEPCION.md) con 50 bloques de recursos y cuatro puertos. | La confirmación de aquel ensayo de seguimiento cayó a 0/3 al segundo 180. |
| Control y datos de difusión | El receptor interpreta CFI, identifica asignaciones de información de sistema y valida [SIB1](CONFIRM_RESULTS.md) mediante CRC y análisis de estructura. | Confirmar todas las oportunidades durante segmentos más largos. |
| Autenticación y registro en laboratorio | El [registro propio](../../registro/README.md) se ensayó con un núcleo local y una estación virtual. | El laboratorio no verifica que el operador acepte el perfil por la radio de la placa. |
| Datos bidireccionales | El [control de HTTPS](../../prueba_https/README.md) distinguió la conectividad del equipo de desarrollo de la del microcontrolador. | Falta una sesión del operador atribuible al ESP32-S3 y una respuesta del servidor transportada por ese enlace. |

## Qué distingue las sesiones

Se compararon [28 reinicios](PILOT_SESSIONS.md) con el mismo método.
La unidad de comparación es la pareja de dos oportunidades de lectura.
Un reinicio sin pérdidas validó al menos una oportunidad en cada una
de sus 22 parejas. Cada reinicio aporta un valor.

| Medida | Las 22 parejas, 13 reinicios | Alguna pérdida, 15 reinicios | Favorece al primero en cruces comparables |
|---|---:|---:|---:|
| Coherencia tardía T11, mayor es favorable | 0,57415 | 0,49140 | 14/18 |
| Dispersión final D11, menor es favorable | 0,35655 | 0,38640 | 16/18 |

Los cruces corresponden a la misma fase y serie. [Dentro de 34
reinicios](PILOT_CHANGES.md) con aciertos y fallos, D11 fue menor
en los aciertos en 34/34, mientras que T11 fue mayor en 25/34.
Son dos preguntas y conjuntos con solapamiento. La dispersión mide
la variación de magnitudes tras ecualizar. Ignora el signo. No se
conocen los símbolos originales para medir EVM o error de bits real.

## Qué mejoró en la placa

| Ensayo físico | Resultado | Qué permite concluir |
|---|---|---|
| [Corrección del giro](ANCHOR_RESULTS.md) | 69 a 165 parejas de 176 | Justificó un ensayo independiente de continuidad. |
| [Renovar el canal en s4 y s8](CONFIRM_RESULTS.md) | 116 a 156 parejas de 176. Primeras lecturas de 44 a 117. Ganó en 8/8 reinicios. | Aumentó la recuperación en 22,73 puntos porcentuales en esa serie. |
| [Tramos consecutivos](CONFIRMHOLD_RESULTS.md) | 189/192 parejas, 333/384 lecturas, 379/380 intervalos dentro del límite. | Pasó la continuidad corta en cuatro tramos de 3,8 s. Falló el criterio conjunto por un intervalo. |
| [Ponderar por fiabilidad](PACED_RESULTS.md) | En 541 asignaciones, 393 frente a 452 aciertos. | Indicio favorable en siete de ocho reinicios admitidos. |
| [Retener el inicio cuando falta el prefijo](SEVEN_BASELINE.md) | En 1.280 comparaciones de TIDE, BUOY y PRISM hubo 1.094 frente a 1.210 aciertos. Se recuperaron 130 y se perdieron 14. | Solo se admitieron 16/24 reinicios. Las diferencias son descriptivas. |
| [Incorporar los pilotos de s7](SEVEN_RESULTS.md) | Un control íntegro de dos. En 80 comparaciones, 62 aciertos por ruta, con tres recuperaciones y tres pérdidas. | Sin contraste principal. No se adopta el cambio. |

Las series usaron condiciones diferentes. No se suman entre sí ni
se extrapolan los tramos cortos a un viaje. Los últimos ensayos de
dos rutas observaron una de cada tres oportunidades de 40 ms para
comparar sobre las mismas muestras.

## Qué queda abierto

El segundo control de SEVEN empezó con 37 de 40 lecturas y terminó
con 25 de 40 en ambas rutas. En 37 pares de igual geometría a 5,76 s
de distancia, la dispersión de la primera mitad aumentó 0,03030 en
mediana. Renovar en s7 no alcanza esos símbolos. El próximo análisis
separa el estado anterior al fallo del deterioro que aparece al fallar.

El archivo local de pilotos hasta este punto verificó 515 archivos,
36 imágenes y 220 registros completos de 254 intentos. Esto mide la
integridad de la documentación experimental, no la tasa de éxito del
receptor. Incluye controles, vetos y series con hipótesis diferentes.
Se conservan los intentos rechazados. No se publicó telemetría de
radio, datos de abonado, perfiles, claves, ubicaciones ni imágenes
ejecutables.
