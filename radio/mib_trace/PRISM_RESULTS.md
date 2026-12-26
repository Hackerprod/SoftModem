# PRISM · Recepción en la placa con dos inicios de lectura

[Comparación de los pilotos y símbolos por resultado](PRISM_QUALITY.md) · [Fase y tiempo](PRISM_TIME.md) · [Registro e integridad](PRISM_INTEGRITY.md) · [Protocolo previo](PRISM_PROTOCOL.md)

En los cuatro reinicios admitidos, los mensajes leídos tuvieron
**mejor coherencia con el piloto tardío y menor dispersión de las
magnitudes ecualizadas** que los que agotaron la decodificación.
Se observó en las dos rutas dentro de cada uno de los cuatro
reinicios, a igualdad de fase, orden, paridad, geometría y RV.
Las mediciones del control dieron un resultado distinto. La calidad
de sus pilotos y símbolos separó mal estos dos desenlaces.

## Evidencia sobre las mismas muestras

A mantiene el inicio nominal en los huecos sin prefijo. B aplica en
esos huecos el desplazamiento de la última detección disponible desde
PH8. Ambas procesan exactamente la misma muestra en cada posición,
con el mismo algoritmo de ecualización y las mismas validaciones.
Se alternó el orden. Se leen SIB1 de difusión pública con el ESP32-S3.
Cada comparación exige que pasen todos los controles del receptor.

Los dos controles técnicos pasaron y se excluyeron. En la serie
principal hubo **4/8 sesiones admisibles**, 320/640 comparaciones y
64/128 identidades. La [revisión de los cuatro vetos](PRISM_INTEGRITY.md)
separa una máscara múltiple, dos fallos temporales de calibración y
un registro de contadores mal formado. No se infieren desenlaces para
las posiciones excluidas. Las letras de la sesión identifican el bloque
de ensayos, las columnas A y B identifican las rutas del receptor.

Las columnas agrupadas cuentan ambas, solo A, solo B y ninguna,
en ese orden. «Cambios» cuenta los inicios distintos. Para comparar
calidad se exige además que las dos rutas hayan obtenido la misma
asignación. Las diferencias son medianas de B menos A. T11 mide la
coherencia temporal de los pilotos y L la dispersión después de la
ecualización. Una subida de T11 y una bajada de L favorecen a B.

| Sesión | SIB1 | Asignación | Válidos A | Válidos B | Cambios | Medibles | Δ T11 | Δ L | Mejoran ambos |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| A2 | 40/0/29/11 | 77/1/1/1 | 40 | 69 | 42 | 40 | 0,09530 | -0,05100 | 30 |
| A3 | 64/4/1/11 | 79/0/0/1 | 68 | 65 | 35 | 35 | -0,00670 | 0,00176 | 8 |
| A4 | 49/3/18/10 | 75/2/2/1 | 52 | 67 | 58 | 53 | 0,02540 | -0,01218 | 26 |
| B3 | 75/0/4/1 | 79/0/1/0 | 75 | 79 | 56 | 55 | 0,03340 | -0,00667 | 25 |
| Total | 228/7/52/33 | 310/3/4/3 | 235 | 280 | 191 | 183 | 0,03670 | -0,01259 | 89 |

De 235/320 a 280/320, aumento descriptivo de 14,06 puntos
porcentuales. A2 aporta 29 de los 45 aciertos netos. A3 pierde
tres, A4 gana quince y B3 gana cuatro. Las 129 comparaciones sin
cambio de inicio dieron 119 dobles aciertos y diez dobles fallos.
Las 64 identidades excluidas dieron 53 aciertos y 11 agotamientos
por ruta. Las 32 posiciones de calibración separadas dieron ocho
aciertos, 23 agotamientos y una ausencia.

## Qué se recuperó y qué se perdió

* B ganó 52 lecturas. En 48 hubo asignación común y A agotó las
  iteraciones. T11 mejoró en 40, L bajó en 43, ambas mejoraron en
  35. Las medianas de las diferencias fueron +0,08025 y −0,04610.
  De esas 48, 28 corresponden a A2 y 16 a A4. En las otras cuatro
  únicamente B obtuvo una asignación.
* B perdió siete lecturas. En cinco obtuvo la misma asignación y
  agotó las iteraciones. En dos perdió la asignación. Cuando solo A
  obtuvo asignación hubo además otro agotamiento de A. Así se
  explican las tres asignaciones exclusivas de A.
* En diez posiciones faltó la asignación en una o ambas rutas. Son
  siete ausencias de A y seis de B, tres de ellas simultáneas.
  Todas tenían un candidato único discrepante. En las siete
  asignaciones unilaterales, el mérito de la ruta con asignación
  fue mayor en seis y el margen también en seis. En B3 PH74 ganó
  B con ambos valores menores. No se eligieron formatos a partir
  de ese dato.

### Desglose de las siete pérdidas de B

Edad en oportunidades desde el prefijo de referencia. Cambio en
muestras de entrada. Código 0 sin asignación, 1 a 8 iteración
aceptada y 9 agotamiento.

| Sesión | PH | Fase | Edad | Cambio | A | B | T11 A | L A | T11 B | L B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A3 | 43 | 4 | 1 | 36 | 2 | 9 | 0,43540 | 0,42754 | 0,40410 | 0,45976 |
| A3 | 61 | 4 | 1 | -5 | 4 | 9 | 0,31700 | 0,42112 | 0,17720 | 0,39312 |
| A3 | 86 | 0 | 1 | -2 | 4 | 9 | 0,40870 | 0,42986 | 0,27440 | 0,40680 |
| A3 | 103 | 4 | 1 | 7 | 6 | 9 | 0,35040 | 0,43715 | 0,35230 | 0,40455 |
| A4 | 12 | 2 | 1 | 12 | 4 | 9 | 0,23080 | 0,37639 | 0,25410 | 0,41055 |
| A4 | 30 | 2 | 2 | 6 | 2 | 0 | 0,65360 | 0,43796 | - | - |
| A4 | 89 | 6 | 4 | 36 | 7 | 0 | 0,36780 | 0,38888 | - | - |

Las cuatro pérdidas de A3 se producen al primer hueco, con ambos
signos del desplazamiento. En tres de las cuatro bajó T11 y en tres
se redujo L aun con la lectura fallida. En esta sesión la mediana
de los cambios de inicio empeoró ligeramente ambos indicadores.
Eliminar el primer hueco tampoco se deduce de los datos. En A2 se
recuperaron once lecturas precisamente en ese primer hueco.

## Alcance

El análisis de datos se condiciona a recibir la asignación. Las
medidas de control sí existen cuando no hay asignación. En 768/768
rutas y posiciones registradas, incluidas identidades, C y D fueron
finitas. Se esperaban 1536 si los ocho reinicios hubiesen pasado.
Cero empates en las rutas de comparación. El control no prueba por
sí solo que se pueda recuperar el mensaje.

**No pasó la condición de 8/8** para plantear el cambio de selección
a partir del barrido. No se sustituyó el CFI. En cada reinicio se
examinaron 96 de 286 oportunidades a intervalos de 120 ms durante
11,4 s. La recepción sostenida a 40 ms sigue pendiente. Ninguna
prueba fue de subida, registro celular o datos con la SoftSIM.
