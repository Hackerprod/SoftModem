# SOLOARENA · La placa ya permite contrastar las dos decisiones

[Plan previo](SOLOARENA_PROTOCOL.md) · [Control anterior](SOLO_RESULTS.md) · [Pilotos y símbolos](PILOT_CHANGES.md)

**Integridad 2/2. Control técnico fallido.** El control de orden 23 no
habilitó las dos series nuevas. Las observaciones siguientes pertenecen
exclusivamente al control. Ningún reinicio se sustituyó. Se mantiene
el requisito de 40 ms de recepción sostenida. No hay promoción a
ENDURANCE ni selección de otro método de decodificación.

## Evidencia física

Recepción pasiva de información pública SIB1 en el ESP32-S3. La imagen
de 511.872 bytes se verificó contra las siete secciones cargadas del
ELF y mediante lectura de la memoria tras la escritura. La gestión
del observador respecto de SOLO admite y registra la reserva temporal.
Las 34 comparaciones de la placa usaron esa ruta. Las 21 repeticiones
de entrada idéntica conservaron bytes, iteración y decisión, incluidas
cinco lecturas rechazadas. Ninguna de las 34 solicitudes observadas usó reserva propia.
La causa de los 43 rechazos de la versión anterior sigue sin demostrarse
de forma retrospectiva. La placa carecía de esa telemetría en SOLO.

| Modo | Fases | Controles idénticos | Comparaciones con suma | Primeras fiables | Aciertos iniciales | Mensajes | Parejas | Racha máxima |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2 | 0 y 4 | 9/9 | 13 | 47/48 | 34 | 76/96 | 47/48 | 2 |
| 3 | 2 y 6 | 12/12 | 0 | 47/48 | 47 | 94/96 | 48/48 | 1 |

De 24 posiciones predeterminadas de control, tres se usaron para
suma según lo previsto. Quedaron 12 y nueve controles por paridad.
Se verificaron 416 Y1, 32 SO1, 208 posiciones de cada subtrama
y ocho sondeos. Dos primeras posiciones sin asignación, PH92 en
el modo 2 y PH20 en el modo 3. Solo se perdió la pareja de PH92.
Las 96 segundas posiciones fueron fiables y 89 fueron aceptadas.

### Calidad tras la ecualización

Medianas de la primera lectura en unidades de 0,0001. Se separa la
ausencia de asignación. La asignación fiable que falla en el modo 2
es un rechazo de CRC en los 13 casos. No se corrige ninguna decisión
primaria con la medición alternativa.

| Modo y resultado | n | T01 | T23 | T11 | D0 | D1 | D11 | Giro absoluto en mrad | Ceros |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 aceptada | 34 | 5404 | 6162,5 | 6212 | 3788 | 3524 | 3549 | 374,5 | 57 |
| 2 fallida | 13 | 4544 | 6120 | 5547 | 4250 | 3971 | 3925 | 538 | 61 |
| 3 aceptada | 47 | 6600 | 7004 | 7269 | 3352 | 3038 | 3036 | 123 | 52 |
| 3 fallida | 0 | — | — | — | — | — | — | — | — |

Las 13 sumas proceden de una sola sesión. Las cifras de la comparación
se presentan en el orden suma y segunda aislada. Los grupos se anidan.
Saldo de perjuicios menos ayudas dividido por las sumas comparables.

| Grupo | Ambas válidas 11 | Solo suma 10 | Solo aislada 01 | Ambas fallan 00 | Saldo |
|---|---:|---:|---:|---:|---:|
| Total de sumas | 8 | 5 | 0 | 0 | −5/13 |
| Mejoran D0, D1 y D11 | 4 | 1 | 0 | 0 | −1/5 |
| Mejoran además T01, T23 y T11 | 1 | 0 | 0 | 0 | 0/1 |
| Resto fuera del grupo de las tres D | 4 | 4 | 0 | 0 | −4/8 |

En PH10 y PH11 la dispersión disminuyó en las tres zonas y la
segunda observación siguió necesitando a la primera. Ningún perjuicio
observado en este control. Faltan los casos de suma en el modo 3 y
ambos bloques principales. No se demuestra equivalencia ni repetición.
Los contrastes previstos en [PILOT_PARITY](PILOT_PARITY.md) y
[PILOT_CHANGES](PILOT_CHANGES.md) no se abren con el control.

### Efecto de la observación doble

Pasaron los 14 intervalos de calibración y las dos transiciones. En
la parte evaluada, 88/95 y 94/95 intervalos de dos pasos dentro del
límite de 9.600.000 ciclos. Las 96 separaciones de primera a segunda
pasaron. Las ocho desviaciones se produjeron después de completar
una pareja, con seis pasos en vez de dos, cerca de 120 ms. En el
modo 2 terminaron en PH10, 42, 58, 62, 64, 94 y 100. En el modo 3
terminó una en PH10. Los dos reinicios tuvieron 12/12 bloques fijos y
89/89 ventanas móviles de ocho con algún mensaje. Estas cuentas se
basan en filas observadas, no cubren los instantes que se saltaron.

| Segunda posición | Casos | Con sucesor | Sucesor en plazo | Ciclos del segundo pase mín. / med. / máx. |
|---|---:|---:|---:|---|
| Control de identidad | 21 | 21 | 16 | 376967 / 496622 / 1194572 |
| Suma y aislada | 13 | 12 | 9 | 381143 / 874901 / 1215077 |
| Sin segundo pase | 62 | 61 | 61 | — |

Ningún caso de memoria sin verificar. El segundo pase y los retrasos
están asociados. Su duración no basta para explicar individualmente
qué trabajo se retrasó. No se descuentan ciclos ni se altera el
resultado técnico. Los siguientes contrastes deben mantener separada
la medición de calidad de la prueba del ritmo de recepción.

## Reproducción

Desde la carpeta de este documento, con Python del ESP-IDF y las fuentes
locales de la misma revisión de NoModem y srsRAN. El turbo utiliza la
misma implementación de srsRAN en ambos pases. El contraste verifica
el efecto de combinar con la primera lectura. No aporta un segundo
decodificador independiente.

~~~text
python -B soloarena_phy_test.py $Stage
python -B soloarena_phy_test.py $Stage --asan
python -B soloarena_transfer_test.py $Stage
python -B soloarena_metrics.py --self-test
python -B soloarena_quality.py --self-test
python -B soloarena_metrics.py soloarenacheck.json
python -B soloarena_quality.py soloarenacheck.json
~~~

El informe de métricas debe terminar con código 2. Las pruebas en PC
separaron el transporte del turbo. Hubo 552 entradas reutilizadas con
dos orígenes para 1.104 comparaciones idénticas en MSVC x86 y x64,
también con AddressSanitizer. Se cubrieron los 92 tamaños, los fallos
de reserva y la restauración de estado. El banco de transferencia con
funciones sustituidas cubrió 102 barridos, 4.896 parejas, 21.216 Y1,
1.632 SO1 y 1.024 paquetes de máscara. Se verificaron 39 rechazos del
generador, 16 pruebas del lector y 729 patrones de calidad. Ninguna
prueba en PC cuenta como recepción física.

| Archivo | SHA-256 |
|---|---|
| soloarena.bin | `A3E7C903D1C8383ABC9F1CD59386E55ACA9946DF33CFB14B37719CBC9D7B5F6C` |
| soloarena.elf | `64C6BD1A71BC3D0134F70A233AEA6665C738DBB7C18E0CDAC943B315224E6445` |
| soloarenacheck.json | `2E91E9CE0C7E8628273A9208D13A7FC75A4C54FF55F34417D72A9795309CF079` |

La consulta de eventos de Monogoto de 08:26:33 a 08:27:14 UTC del
26 de diciembre de 2026 devolvió cero eventos sin sesión de datos.
No hubo pruebas de transmisión, registro de red ni uso de claves
celulares. Se mantienen MicroCore y las imágenes de recuperación.

El cruce de la decisión aislada y el siguiente intervalo da 5/5
saltos tras controles con ocho intentos agotados y 0/16 tras controles
aceptados. Tras una suma hubo 2/5 saltos cuando la aislada agotó sus
intentos y 1/7 cuando acertó. La aislada que acertó al quinto intento
en PH61 también precedió a un salto. La segunda lectura primaria de PH103 fue aceptada en ambos modos.
En el modo 2 también hubo una sombra válida en esa posición. En el
modo 3 no hubo sombra allí. Ambas posiciones finales carecen de sucesor. Ningún fallo de la aislada se contó como rechazo de la
primaria.

## Validación independiente de Sol D

Sol D regeneró las fuentes desde DUAL, comprobó las siete secciones
y los resúmenes del ELF y de la imagen, leyó las filas de las dos
rondas y contrastó los resultados sin reutilizar las tablas del
informe. Ninguna coincidencia con los 56 barridos anteriores.
Confirmó los recuentos del control y la ausencia de una repetición
prospectiva. Las tablas históricas de cambios y paridad también se
reprodujeron. Dictámenes separados de integridad satisfactoria,
continuidad por filas satisfactoria y calendario fallido.
