# Compensacion sintetica de frecuencia LTE

Ejecutar python -B cfo.py en radio para regenerar este archivo. NumPy 2.5.3,
semilla 871309. Cada fila usa 32 pares, 32 controles de ruido y 32 de PSS sola.
Tres flujos independientes sin reinicio entre filas. Ambos metodos reciben la misma
captura. FDD y TDD, ambas mitades equilibradas. PCI y retardo aleatorios.
Canales de sensibilidad.py con eco de fase uniforme. SNR referida al trayecto
directo. Se prueban las frecuencias del banco y sus puntos medios.

Banco en Hz por orden de desempate (0, -3750, 3750, -7500, 7500). Se aplica detect sin cambios
a cada correccion. Se conserva el mayor producto normalizado PSS por SSS
entre los resultados aceptados con ambos umbrales originales de 0.65.
Una alarma por captura como maximo. Exacto exige PCI, duplex, mitad e inicio
util directo. Tiempo indica solo error de muestra. Identidad incluye duplex y mitad.

## Totales por metodo sobre 1728 capturas por clase

| Resultado | Original | Banco |
|---|---:|---:|
| exacto | 640 | 1249 |
| omitido | 1084 | 461 |
| tiempo | 4 | 18 |
| identidad | 0 | 0 |
| ruido | 0 | 0 |
| pss | 0 | 0 |

El banco pierde 3 aciertos originales. Ruido y pss cuentan falsas
alarmas. Con cero falsas alarmas en 1728 ensayos independientes el limite superior
unilateral del 95% para la tasa media de esa clase es 0.173%.
No garantiza ese limite por fila ni en radio real.

## Desglose original/banco

| Canal | SNR dB | Hz | Exacto | Omitido | Tiempo | Identidad | FP ruido | FP PSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| directo | 6 | -7500 | 0/32 | 32/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 6 | -5625 | 32/32 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 6 | -3750 | 32/32 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 6 | -1875 | 32/32 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 6 | 0 | 32/32 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 6 | 1875 | 32/32 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 6 | 3750 | 32/32 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 6 | 5625 | 32/32 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 6 | 7500 | 0/32 | 32/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| corto | 6 | -7500 | 0/31 | 32/0 | 0/1 | 0/0 | 0/0 | 0/0 |
| corto | 6 | -5625 | 0/32 | 32/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| corto | 6 | -3750 | 31/31 | 1/0 | 0/1 | 0/0 | 0/0 | 0/0 |
| corto | 6 | -1875 | 31/31 | 0/0 | 1/1 | 0/0 | 0/0 | 0/0 |
| corto | 6 | 0 | 31/31 | 0/0 | 1/1 | 0/0 | 0/0 | 0/0 |
| corto | 6 | 1875 | 31/31 | 0/0 | 1/1 | 0/0 | 0/0 | 0/0 |
| corto | 6 | 3750 | 31/32 | 1/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| corto | 6 | 5625 | 0/32 | 32/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| corto | 6 | 7500 | 0/30 | 32/0 | 0/2 | 0/0 | 0/0 | 0/0 |
| largo | 6 | -7500 | 0/31 | 32/0 | 0/1 | 0/0 | 0/0 | 0/0 |
| largo | 6 | -5625 | 0/30 | 32/2 | 0/0 | 0/0 | 0/0 | 0/0 |
| largo | 6 | -3750 | 7/30 | 25/1 | 0/1 | 0/0 | 0/0 | 0/0 |
| largo | 6 | -1875 | 32/32 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| largo | 6 | 0 | 31/31 | 0/0 | 1/1 | 0/0 | 0/0 | 0/0 |
| largo | 6 | 1875 | 31/32 | 1/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| largo | 6 | 3750 | 4/29 | 28/1 | 0/2 | 0/0 | 0/0 | 0/0 |
| largo | 6 | 5625 | 0/30 | 32/2 | 0/0 | 0/0 | 0/0 | 0/0 |
| largo | 6 | 7500 | 0/30 | 32/0 | 0/2 | 0/0 | 0/0 | 0/0 |
| directo | 0 | -7500 | 0/31 | 32/1 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 0 | -5625 | 0/32 | 32/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 0 | -3750 | 14/31 | 18/1 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 0 | -1875 | 31/31 | 1/1 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 0 | 0 | 32/32 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 0 | 1875 | 32/32 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 0 | 3750 | 13/32 | 19/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 0 | 5625 | 0/31 | 32/1 | 0/0 | 0/0 | 0/0 | 0/0 |
| directo | 0 | 7500 | 0/32 | 32/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| corto | 0 | -7500 | 0/14 | 32/17 | 0/1 | 0/0 | 0/0 | 0/0 |
| corto | 0 | -5625 | 0/10 | 32/22 | 0/0 | 0/0 | 0/0 | 0/0 |
| corto | 0 | -3750 | 0/15 | 32/16 | 0/1 | 0/0 | 0/0 | 0/0 |
| corto | 0 | -1875 | 7/10 | 25/21 | 0/1 | 0/0 | 0/0 | 0/0 |
| corto | 0 | 0 | 17/17 | 15/15 | 0/0 | 0/0 | 0/0 | 0/0 |
| corto | 0 | 1875 | 9/13 | 23/19 | 0/0 | 0/0 | 0/0 | 0/0 |
| corto | 0 | 3750 | 0/13 | 32/18 | 0/1 | 0/0 | 0/0 | 0/0 |
| corto | 0 | 5625 | 0/10 | 32/22 | 0/0 | 0/0 | 0/0 | 0/0 |
| corto | 0 | 7500 | 0/14 | 32/18 | 0/0 | 0/0 | 0/0 | 0/0 |
| largo | 0 | -7500 | 0/2 | 32/30 | 0/0 | 0/0 | 0/0 | 0/0 |
| largo | 0 | -5625 | 0/0 | 32/32 | 0/0 | 0/0 | 0/0 | 0/0 |
| largo | 0 | -3750 | 0/0 | 32/32 | 0/0 | 0/0 | 0/0 | 0/0 |
| largo | 0 | -1875 | 0/0 | 32/32 | 0/0 | 0/0 | 0/0 | 0/0 |
| largo | 0 | 0 | 1/1 | 31/31 | 0/0 | 0/0 | 0/0 | 0/0 |
| largo | 0 | 1875 | 0/0 | 32/32 | 0/0 | 0/0 | 0/0 | 0/0 |
| largo | 0 | 3750 | 0/1 | 32/31 | 0/0 | 0/0 | 0/0 | 0/0 |
| largo | 0 | 5625 | 0/0 | 32/32 | 0/0 | 0/0 | 0/0 | 0/0 |
| largo | 0 | 7500 | 0/1 | 32/31 | 0/0 | 0/0 | 0/0 | 0/0 |
