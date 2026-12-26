# EARLY · ¿Ayuda la referencia del símbolo 4 a leer el inicio de SIB1?

26 de diciembre de 2026 · [Protocolo previo](EARLY_PROTOCOL.md) · [Análisis previo](LEAD_RESULTS.md) · [Progreso acumulado](PROGRESS-SEVEN.md)

**Ninguno de los dos controles físicos cumplió los requisitos.** Se
conservaron ambos intentos. La serie de ocho reinicios quedó sin iniciar.
No se pudo determinar si la corrección mejora la recepción sostenida.
Se mantiene el método de referencia para las comparaciones.

## Qué se intentó aislar

[LEAD](LEAD_RESULTS.md) encontró mayor dispersión de los primeros
símbolos en la lectura fallida en siete de ocho reinicios comparables
con inicio nominal. En la lectura anterior se observó en cinco de
ocho. Con inicio retenido fueron cuatro de cuatro y dos de cuatro,
respectivamente. Estas relaciones no establecen una causa ni dan una
alerta anticipada consistente.

Astra propuso y Sol B revisó la comparación sobre una misma captura.
Luna implementó dos recorridos con el mismo inicio, control y pesos.
El segundo aprovecha los pilotos de s4 ya presentes en la captura para
ajustar la estimación de los puertos 0 y 1 desde el primer símbolo de
datos hasta s3. Los símbolos posteriores se contrastan mediante huella
y recuento en la placa. El instrumento separa la dispersión temprana
De, la intermedia Dm y el cambio de las referencias I04. La dispersión
mide variación de magnitudes tras la ecualización. Sin conocer los
símbolos originales no mide el error vectorial real.

## Los dos controles en el ESP32-S3

| Control | C1 | F1 | Y1 | Motivo del veto |
|---|---|---|---|---|
| S1 · modo 2 | 96/96 | 32/32 | 208/208 | Solo 14 de 16 grupos con asignación en ambas rutas |
| S2 · modo 3 | 96/96, err=4 | 0/32 | 0/208 | Error de cierre de C1. El lector rechazó continuar con F1 |

**S1 tuvo recepción y un registro completo.** Se validaron las dos
copias, los enlaces y las sumas de control. En las 96 posiciones tras
la calibración hubo 60 asignaciones dobles, repartidas entre 51/80
contrastes y 9/16 identidades. En las identidades las dos rutas
reciben el mismo tratamiento, para comprobar que coinciden.
Cada grupo debía incluir al menos una asignación doble.

| Tipo | Fase | A primero, paridad 0 | A primero, paridad 1 | B primero, paridad 0 | B primero, paridad 1 |
|---|---|---:|---:|---:|---:|
| Identidad | 0 | 0/2 | 0/2 | 1/2 | 1/2 |
| Identidad | 4 | 2/2 | 1/2 | 2/2 | 2/2 |
| Contraste | 0 | 3/10 | 6/10 | 3/10 | 7/10 |
| Contraste | 4 | 6/10 | 9/10 | 8/10 | 9/10 |

Las posiciones de las dos celdas vacías fueron PH8 y PH56, y PH32 y
PH80. Ninguna de esas cuatro posiciones incluyó detección del prefijo.
Las identidades excluían reutilizar el desplazamiento anterior por
diseño. Esta coincidencia no permite atribuir el fallo al prefijo.
La ausencia de asignación tampoco mide la ausencia de señal.

Como control del recuento, Sol D leyó en los 80 contrastes 35 dobles
aceptaciones, dos solo de A, una solo de B y 42 sin aceptación. De las
42, 29 carecían de asignación y 13 agotaron ambas rutas. Este recuento
documenta el veto. Se excluye S1 del análisis de efecto y de las
comparaciones de calidad del ensayo principal.

**S2 señaló una anomalía temporal durante la calibración.** Las dos
copias C1 guardan el código 2 con estado 10 en PH2, PH6 y PH7. La
función coast_source comprueba en esas posiciones que el paso sea dos
y que el intervalo temporal sea positivo. El mismo código representa el
incumplimiento de cualquiera de estas condiciones. El cierre contabiliza
también un indicador global y otros fallos. No se puede separar el cuarto
incremento del contador como otro incidente físico. El archivo no tiene
los intervalos de Y1 ni las medidas de F1 del segundo control. No se
puede decidir qué condición falló, ni atribuirlo al ruido o al cable.

**Sol D confirmó la integridad de la evidencia para documentar los
vetos y rechazó la admisión científica.** La puerta exigía dos de dos.
No se hicieron sustituciones ni se evaluaron magnitud, repetibilidad o
continuidad sobre los cero reinicios principales. Tampoco se hizo una
prueba de enlace ascendente. El receptor trabajó en modo pasivo.
La consulta de eventos de Monogoto durante la ventana de prueba
devolvió cero eventos y no había sesión de datos activa.

## Cómo se verificó el instrumento

* Se conservó el archivo previo de 515 elementos, con 111 prefijos y 61
  barridos reservados. El banco de Windows pasó con MSVC de 64 bits
  y advertencias como errores. La corrección del banco adaptó la
  inicialización de la memoria compartida a C++ y ejercitó los auxiliares.
  La imagen de la placa permaneció idéntica.
* Las 14 pruebas de lector e informe pasaron en Python normal y optimizado.
  Un control independiente en RAM verificó 18 conversiones de registros,
  rechazó 121 alteraciones y 48 cambios de estado no válidos. En MSVC
  de 32 y 64 bits, con ASan y dos modos de punto flotante, se comprobaron
  7.650 combinaciones de posición de piloto y región de datos, con
  3.182.400 consultas por configuración. Estos controles adicionales son
  verificaciones locales de software. Los archivos de señal quedan
  fuera del repositorio público.
* La compilación ESP-IDF 5.5.3 produjo 540.960 bytes. Se cotejaron siete
  secciones del ELF y los símbolos de radio con el receptor de partida.
  Se verificó la aplicación anterior, se escribió solo la partición de
  aplicación y se volvió a verificar en la placa. EARLY quedó instalado.
  Se comprobaron las tres copias de recuperación y el estado limpio
  de MicroCore.
* La procedencia se conserva en [SEVEN](SEVEN_INTEGRITY.md) y
  [PRISM](PRISM_REFERENCE.md). La nueva intervención es local. NoModem
  es la base heredada. La consulta de PCFICH de srsRAN fue una referencia.

### Verificación disponible en el repositorio

~~~powershell
python -B early_metrics.py --self-test
python -B -m unittest lead_quality_test
~~~

Con el directorio de compilación local y los registros originales se
pueden repetir los controles adicionales. La salida de early_metrics
con earlycheck.json debe devolver código 2 por los dos vetos.

~~~powershell
python -B early_firmware_test.py "$Stage/prism/dl_rar.c"
python -B early_metrics.py earlycheck.json
python -B pilot_archive.py "$Stage"
~~~

| Archivo local | SHA-256 |
|---|---|
| early.bin | `b9fbfadf8eb6e34b17cd083117eb1a49e6799b8bc79135bc66af5e18ff6f0e15` |
| early.elf | `616127876f7604cac9d8eecddc73dc85fdbc819cf03cc1097199b1ba8e642d25` |
| app_main.c | `dc44e6e15dc73d05e331a8973bf61f328560263e7303d582a516d9a3006e376f` |
| dl_rar.c | `dd8868eb20a94ecad547350768414f7c1432b66ba6dc31622cbc02430d9b35f8` |
| earlycheck.json | `14b829b60dd0bb33186d2e174d2e79c1398c262e70d531e2eb7716ab411d926b` |
