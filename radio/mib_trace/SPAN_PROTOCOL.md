# SPAN · Predicción independiente de los pilotos finales

Astra propone. Recepción física de difusión pública exclusivamente en
el ESP32-S3. Se mantienen la adquisición, seguimiento, búsqueda, todos
los controles y la decisión de EPOCH. Sin credenciales, transmisión,
identificadores, tráfico privado ni muestras exportadas.

## Pregunta de calidad

La referencia A es el canal crudo original. B aplica exactamente el
estimador P previo a s11 de EPOCH desde s0 hasta el final, sin el ajuste
en s11. Se mantienen SMT y las renovaciones de s4 y s8 de EPOCH, con
paridad de s8 según el mismo calendario. Siempre una sola decisión por
observación y la marca A o B por pareja antes de conocer el resultado.
Se preserva el ángulo original en el seguimiento, T01 en s7 y T23 de
A y B en las posiciones reservadas de s8. Los estimadores se comparan
sobre la misma rejilla. D0 y D1 conservan sus definiciones.

Reservar todos los pilotos de s11. Para puertos 0 y 1 en el segmento
[lo,hi) sin cruzar DC, usar la referencia crs_ref(11,4,1) y la misma
geometría de s4. Con i=j+right de EPOCH, predecir con la media de los
nodos max(lo,i−1) y min(hi−1,i) del mismo puerto. Ambos extremos usan
un único vecino. En A se usa control->h0/h1, en B la estimación
congelada desde s4. No se renueva el canal en s11 ni se cambia la
ganancia. Calcular T11a y T11b como coherencias complejas en los mismos
4·nr pilotos, incluidos dos extremos por segmento. Evaluar D11 en A
y B en las 64·nr componentes desde n0+80·nr hasta el total n0+n1,
incluidos los ceros. Comprobar inicio, fin y cuentas efectivas antes
de reducirlas. Eliminar la tabla P y sus cálculos en sombra.

## Medición de las referencias de control de una misma captura

En REUSE las dos máscaras repetían las transformadas rápidas con idéntica
entrada. Aquí se evalúa explícitamente compartir únicamente los tres
resultados de FFT sin procesar en las dos inspecciones de una misma
captura, tras terminar la decisión de SIB1. Se mantienen independientes
la estimación de pilotos, la elección de referencias de cada subtrama,
el procesamiento de todos los elementos de control, las tres hipótesis
CFI, sus LLR, aleatorización, decisiones y veto de SF6. No se reutilizan
los estimadores, resultados de máscaras, votos ni datos de otra captura.
No se toca la estimación inicial del CFI en coma flotante, la decisión
principal ni el prefetch del PDSCH.

Un único ámbito para dos llamadas contiguas SF5 y SF6 en la ruta
activa de la misma inspección, con idénticos words, n, start y CFO.
Sin compartición persistente entre inspecciones. Prestar temporalmente
los 7.200 primeros bytes del espacio de trabajo alineado del decodificador
que ya ha terminado, de tamaño comprobado de al menos 3·600·2 enteros
de 16 bits. Liberar lógicamente los tres bancos y borrar los datos en
todos los caminos, sin reutilizar antes de terminar ambos recorridos y
unir los trabajos de cada núcleo. Marcar fallo y mantener las
comprobaciones originales si faltan memoria o condiciones. No acceder
a otras áreas ni cambiar el firmware de base, la salva o MicroCore.

Los tres símbolos son 1, 0 y 2. Tomar los enteros complejos de la FFT
rápida SF5 antes de ensanchar, 300 tonos a cada lado de DC, sin DC.
Reconstrucción con el mismo factor binario de la función rápida original.
En los tres símbolos de SF6 usar solo las posiciones activas de la
misma rejilla. No deben tocarse bins sin reconstruir. Verificar igualdad
bit a bit en la placa frente a la ruta original antes de activar.

## Ensayo sombra SPANCHECK y condiciones de activación

Dos reinicios nuevos en modos 23 inversión 00 con 96 posiciones cada uno.
En SF6 de cada inspección repetir las tres FFT originales y comparar
los 600 tonos complejos por símbolo, bit a bit antes de la función
común que forma los canales y LLR. En sombra la decisión queda siempre
en manos de la ruta original. Si cambia el tratamiento de REG entre
rutas, hay que comparar además cada LLR. Por diseño se exige que sea
el mismo código. Ambas rutas pasan siempre los mismos índices activos.
Exigir 192 parejas completas de máscaras y **345.600 comparaciones**
sin una sola discrepancia, las dos rondas de transporte completas y todos
los vetos PROBE, REUSE, SI y SF6. Incluye fallos de lectura y ausencia de
asignación. Sin sustituciones. Cronología separada en sombra. Se mide el
coste de las tres FFT originales y el de almacenar, restaurar y borrar,
excluyendo las comparaciones. Exigir ahorro neto medio positivo en ambos
reinicios para activar. Reportar si alcanza 1 ms sin presuponerlo.
La sombra nunca suma datos a otra serie.

## Ensayo activo y continuidad

En caso de activación ocho reinicios 23232323, inversión 00111100.
Mismo ABBA e inversión por pareja y paridad de s8 que EPOCH, 8 de
calibración cruda y 44 parejas, sin condicionar los métodos al resultado.
Ninguna sustitución. Para comparar la primera lectura usar los estratos
de EPOCH y contar explícitamente las no asignadas. En cada sesión votar
con las medianas de las diferencias de B menos A por asignación fiable
tras calibración, incluidos CRC negativos. Exigir en cinco o más de ocho
sesiones simultáneamente D0, D1, D11 menores y T01, T23, T11 mayores.
Exigir también T11 mayor y D11 menor en las medianas agrupadas. Exigir
18 parejas válidas más sobre las 176 por brazo y más parejas válidas en
al menos cinco reinicios. Se exigen 768 posiciones con ambas inspecciones
completas, las 1.536 copias, 760 intervalos positivos de dos pasos y
todos los controles sin incidencias, incluidos los alternativos en ambas
fases de ambos sondeos con límite estricto <0,25. En modo activo se usan
las tres rejillas de la misma captura en cada SF6, sin recalcularlas y
sin saltar comprobaciones, ni sustituir una ausente. La falta de esta
cobertura invalida la selección aunque haya decodificaciones.

Solo si cumple todo, HOLD independiente 2323, inversión 0000, 8 iniciales
y 96 en B por sesión con paridad programada. Todos los controles de
SPAN y HOLD. Se exigen en los cuatro reinicios los 95 intervalos
positivos de dos pasos de la zona B, los 12 bloques fijos de ocho
con al menos una lectura estricta por bloque y racha máxima de fallos
≤8 incluidas las puntas. Informar además los siete intervalos iniciales
y la transición por separado. No saltar directamente al ensayo prolongado.

## Contrato

Aplicar span_phy.transform(text) a make_epoch.downlink(text) y
span_bank.transform(text,shadow) al resultado. Para aplicación usar
make_epoch.epoch o make_epochhold.epochhold, sustituir los tipos por
span_phy.DECL y registrar los campos con span_bank.DECL en ambas partes.
Mantener las estructuras de EPOCH en el mismo orden y anchos, con las
sustituciones t11p por t11a, d11p por edge (número de pilotos de extremo
realmente usados), n11 por updates11 (debe valer cero), nheld11 por
held11 (número de predicciones reales). Conservar late_current y
epoch_current. Banderas de EPOCH solo bits 0 a 4, sin parity11.
Los índices sin asignación retienen exclusivamente b y parity tras
calibración. Transporte Y1 y Y1END idéntico a X1 y X1END con versiones
3 y 131 y estos cambios. JSON grupo span en vez de epoch.

Contrato de banco en span_bank.DECL. Para el par activo sustituir las
dos llamadas fast5, fast6 contiguas de inspect_capture por esta función.
Conservar la ruta independiente original para todo lo demás. Emplear
contador de ciclos de 32 bits por tramo y acumuladores de 64 bits.
En sombra cmp mide tonos complejos comparados y bad las discordancias.
En activo cmp, bad y orig valen cero. n cuenta parejas invocadas, ok
parejas entregadas con los tres símbolos y limpieza completa, put y
get símbolos guardados y restaurados, clear borrados completos de las
tres rejillas, err cualquier fallo y orig, save, load y wipe son ciclos
totales en cada etapa. Imprimir y reiniciar una vez tras Y1END y antes
de RUSE. Línea única incluso si no hay posiciones. El modo de sombra es
constante de generación. No emitir información adicional de la señal.

~~~c
struct span_bank_stats {
    unsigned n, ok, put, get, clear, err, cmp, bad;
    uint64_t orig, save, load, wipe;
};
extern struct span_bank_stats span_stats;
void span_masks(const uint32_t *words, int n, int start, float cfo,
                unsigned *fallback, unsigned *five, unsigned *six);
~~~

~~~text
BANK shadow=N n=N ok=N put=N get=N clear=N err=N cmp=N bad=N orig=N save=N load=N wipe=N
~~~
