# BUOY · ¿Qué cambia al conservar el inicio durante un hueco?

[Plan](BUOY_PROTOCOL.md) · [Pilotos y dispersión por sesión](BUOY_QUALITY.md) · [Integridad y exclusiones](BUOY_INTEGRITY.md)

**Arranque y controles PASS 2/2. Serie principal FAIL 5/8.** El ESP32-S3
inició y completó los controles después de recuperar 960 bytes. Los
dos reinicios fallidos anteriores de FOCAL quedan registrados aparte.
A2 no cubrió una combinación de fase, orden y paridad. B1 y B4 informaron
errores internos al cerrar el primer registro. Se admitieron 400 de
640 comparaciones y 80 de 128 identidades. El análisis es descriptivo.
No se habilita una sustitución del formato elegido ni se aprueba
una hipótesis de recuperación en la serie incompleta.

## Resultado en la misma señal

A usa el inicio nominal si no detecta un prefijo. B conserva el último
desplazamiento medido desde PH8 en esos huecos. Mismas muestras y
mismos pesos de canal, invirtiendo el orden de las rutas según el plan.
Las columnas dobles siguen el orden 11, 10, 01 y 00. Las diferencias son
medianas de B menos A entre cambios efectivos con igual geometría.

| Sesión | Aciertos conjuntos | Asignaciones | Válidos A | Válidos B | Cambios | Medibles | Δ T11 | Δ L | Mejoran ambos |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| A1 | 61/1/16/2 | 77/1/1/1 | 62 | 77 | 61 | 58 | 0,04965 | -0,04343 | 40 |
| A3 | 75/1/1/3 | 76/1/1/2 | 76 | 76 | 51 | 48 | 0,01370 | -0,02516 | 31 |
| A4 | 72/2/1/5 | 73/2/1/4 | 74 | 73 | 36 | 33 | 0,00320 | 0,00295 | 7 |
| B2 | 79/0/0/1 | 79/0/0/1 | 79 | 79 | 49 | 48 | 0,01015 | -0,00713 | 17 |
| B3 | 47/0/30/3 | 72/0/6/2 | 47 | 77 | 48 | 40 | 0,22720 | -0,09226 | 35 |
| Total | 334/4/48/14 | 377/4/9/10 | 338 | 382 | 245 | 227 | 0,02390 | -0,01886 | 130 |

A aceptó 84,50 % y B 95,50 %. El saldo es de +44 en 400 comparaciones.
Dos sesiones mejoraron, dos empataron y una perdió una lectura.
En las 155 ocasiones sin cambio de inicio, 149 fueron aciertos
en ambas rutas y seis fallos en ambas. En 245 cambió el inicio.
Las 80 identidades programadas y excluidas del contraste sumaron 70
aciertos, nueve agotamientos y una ausencia en cada ruta. Las 40
posiciones de calibración separadas dieron ocho aciertos y 32
agotamientos.

De las 48 nuevas aceptaciones, 39 superaron un agotamiento con igual
asignación y nueve obtuvieron una asignación que A no había encontrado.
Las cuatro pérdidas fueron de asignación. De las 14 dobles pérdidas,
diez carecían de asignación y cuatro agotaron el decodificador en
ambas rutas.

## Señal cuando se recupera el bloque de datos

De los 39 rescates comparables, 15 pertenecen a A1 y 24 a B3.
Mejoraron simultáneamente T11 y L en **38/39**. T11 mediano pasó de
0,29420 a 0,56340 y L de 0,46392 a 0,35886. Las medianas de
diferencias pareadas fueron +0,23450 y −0,10665. En la excepción A1
PH48, el cambio de inicio de −16 muestras pasó de 0,47920 a 0,43050
en T11 y de 0,36745 a 0,37639 en L. Esta excepción impide deducir
la aceptación solo del signo de las dos medidas.

En los 185 cambios medibles con dos aceptaciones, las diferencias
medianas fueron +0,01330 y −0,01088. Las dos medidas mejoraron a la
vez en 91/185. Entre los tres cambios comparables con doble agotamiento
mejoraron ambas en uno. Ninguna de estas dispersiones mide EVM contra
los símbolos transmitidos.

Al comparar la misma fase con 5,76 s de separación, A pasó de 188 a
150 aceptaciones y B de 189 a 193 sobre 200. Se perdieron 45 y se
recuperaron siete en A. Se perdieron siete y se recuperaron once en B.
Ninguna de las sesiones logró las 80 comparaciones sin pérdida.
El tramo de 11,4 s solo observa 96 de 286 ocasiones y no acredita
recepción sostenida a 40 ms.

## Formato de control

Cada lectura primaria elige un CFI por correlación de PCFICH. El
barrido separado prueba las tres posibilidades con el mismo decodificador
de asignaciones públicas. Un candidato en esa búsqueda no confirma
el contenido. Las filas de control y de datos no se imputan entre sí.

| Ruta | Desenlace | n | CFI 1/2/3 | Empates | Mérito | Margen | T11 | L |
|---|---|---:|---|---:|---:|---:|---:|---:|
| A | Discrepa sin asignación | 13 | 0/7/6 | 0 | 0,26020 | 0,05820 | - | - |
| A | Agotado | 43 | 43/0/0 | 0 | 0,41780 | 0,43880 | 0,29420 | 0,46392 |
| A | Sin candidato | 6 | 6/0/0 | 0 | 0,37370 | 0,32600 | - | - |
| A | Aceptado | 338 | 338/0/0 | 0 | 0,55545 | 0,67180 | 0,61490 | 0,36070 |
| B | Discrepa sin asignación | 13 | 0/6/7 | 0 | 0,20550 | 0,04760 | - | - |
| B | Agotado | 4 | 4/0/0 | 0 | 0,54615 | 0,42040 | 0,38000 | 0,40362 |
| B | Sin candidato | 1 | 0/1/0 | 0 | 0,26790 | 0,06890 | - | - |
| B | Aceptado | 382 | 382/0/0 | 0 | 0,55630 | 0,63875 | 0,61830 | 0,35164 |

En 23 posiciones faltó al menos una asignación. Son 33 ausencias
de ruta. En 26 de ellas, repartidas entre 17 posiciones de las cinco
sesiones, hubo un candidato único y fue diferente del CFI intentado en
**26/26**. En las otras siete lecturas, seis posiciones, no hubo
candidato. No hubo candidatos múltiples ni actividad en el control
SF6. Las cinco sesiones aportaron respectivamente 3, 4, 6, 1 y 3
posiciones de discordancia única. No se fija el valor de CFI a pesar
de que el barrido solo encontró candidatos del primer formato.

El mérito y margen fueron menores en las ausencias que en los aciertos
en cada una de las cinco sesiones tras controlar fase, orden y paridad,
incluso añadiendo el prefijo. En B hubo 13 discrepancias, una ausencia
sin candidato y cuatro agotamientos. Las 800 decisiones primarias
comparadas tenían mérito positivo. El mínimo registrado fue 0,0054,
sin empates ni márgenes redondeados a cero. La diferencia de
inicialización con [srsRAN](FOCAL_PROTOCOL.md) no cambia la elección
con las puntuaciones de estas observaciones. No se compararon las
cadenas completas con bibliotecas distintas.

## Límites

Los fallos en la lectura de control y los agotamientos con asignación
son fenómenos observables distintos. B3 y A1 concentran todos los
rescates con asignación común. El veto por ausencia en dos identidades
puede retirar una sesión especialmente débil. Los tres vetos impiden
generalizar porcentajes. Se observó difusión pública en recepción
pasiva, sin conexión de la SoftSIM ni órdenes de transmisión. El SDK
incluye rutinas genéricas de calibración PHY. La inspección del binario
no es una medición de emisiones físicas.

## Dictamen independiente D

Sol reconstruyó las tablas desde los registros sin usar el lector
del proyecto. Confirmó los enlaces y ambas rondas, los ocho barridos
nuevos, las exclusiones, la memoria del ELF y las siete secciones.
PASS del instrumento y de ambos controles. FAIL de integridad de
la serie principal. Solo cuatro de doce pares de reinicios del
mismo modo son comparables. Los dos indicadores favorecieron al
reinicio con más aciertos en 3/4 de A y 1/3 de B con un empate en B.
La repetibilidad y la continuidad siguen sin demostrarse.
