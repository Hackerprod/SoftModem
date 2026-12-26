# Contraste exploratorio a 16 MS/s

Desde esta carpeta ejecutar `python banco.py` y luego `python tabla.py` con Python 3 y NumPy (ejecución local con 2.5.3). El primer programa genera [resultados.json](resultados.json) y el segundo imprime las tablas. Se usan los mismos archivos de relaciones que en periodicidad, sin remuestreo, hardware, identificación ni decodificación. Cada serie conserva 53 de 54 archivos tras excluir más del 1 % de pares int8 con alguna componente extrema.

## Validación temporal

Seis centros alt pasan en las tres series. En 2626300 alt la validación falla en gps02. Ningún direct pasa. Cada celda muestra las medianas alt / direct de la segunda mitad. El signo + indica p global ≤ 0,05 y una mediana superior a ambos controles. La comparación entre rutas es descriptiva.

Para cada archivo I − jQ, dividir en dos mitades de 8000. En cada una, multiplicar la muestra conjugada por la combinación lineal de las muestras a 1066 y 1067 posiciones con pesos 1/3 y 2/3. Usar exclusivamente los 6933 inicios válidos. La máscara circular suma siete intervalos útiles de 3200/3 con prefijos de 250/3 y seis de 75, redondeando los límites acumulados. Para cada fase tomar el módulo de la diferencia entre medias interior y exterior del producto, ponderar por la raíz del producto de los dos conteos dividido por el total dentro de la raíz y dividir por la potencia media de ambas ramas. Elegir el máximo en la primera mitad y evaluar esa misma fase en la segunda.

Repetir el procedimiento completo para los ajustes −33, 0 y +33 muestras, en ese orden en el JSON. Los extremos son controles próximos a los de periodicidad escalados a la tasa nativa. Para cada ajuste y serie comparar cada mediana de dos o tres archivos con el máximo de 18 medianas de cada uno de 39 sustitutos. Cada sustituto conserva la magnitud FFT del archivo completo y usa fases uniformes independientes. La p es uno más el número de máximos iguales o superiores dividido entre 40. La corrección cubre grupos dentro de cada ajuste y serie. Las mitades contiguas pueden compartir transitorios y efectos de captura que el modelo nulo altera. Se reutilizan las grabaciones originales.

## Tablas y contraste espectral

La segunda tabla compara perfiles alt de 2362530 y 2363730 por vuelta de 18 archivos. Se promedia la potencia FFT en bandas de 50 kHz y se convierte a dB. Se calcula Pearson entre el primer perfil en [−6800, 6800) kHz y el segundo en las mismas bandas más el desplazamiento indicado en kHz. El signo opuesto comprueba la convención IQ. Se omiten gps01 vuelta 1 y gps02 vuelta 2 por saturación en 2362530. El desplazamiento −1000 supera a −800 y −1200 en 3 de 7 vueltas, y +1000 supera a sus vecinos en 1 de 7. No hay desplazamiento estable demostrado. La forma del filtro también puede influir en las correlaciones.

| Centro | gps01 | gps02 | gps03 |
|---|---|---|---|
| 2250000 | 0.18 / 1.13 | 1.30 / 0.71 | 1.01 / 0.30 |
| 2251200 | 0.88 / 0.85 | 0.95 / 1.01 | 1.20 / 0.48 |
| 2362530 | 10.88+ / 1.12 | 3.43+ / 0.31 | 9.18+ / 1.03 |
| 2363730 | 8.28+ / 0.51 | 6.66+ / 0.56 | 10.13+ / 1.27 |
| 2400000 | 5.38+ / 0.48 | 9.04+ / 0.47 | 7.16+ / 0.82 |
| 2520072 | 5.52+ / 0.64 | 8.82+ / 2.28 | 9.08+ / 0.91 |
| 2521272 | 5.53+ / 0.76 | 6.64+ / 0.44 | 8.02+ / 0.96 |
| 2625100 | 5.55+ / 1.67 | 7.13+ / 0.20 | 11.44+ / 0.76 |
| 2626300 | 10.47+ / 1.20 | 1.09 / 0.72 | 13.48+ / 1.02 |

| Serie y vuelta | -1200 | -1000 | -800 | +800 | +1000 | +1200 |
|---|---|---|---|---|---|---|
| gps01 2 | -0.173 | -0.136 | -0.219 | -0.063 | -0.060 | -0.094 |
| gps01 3 | 0.358 | 0.440 | 0.486 | 0.690 | 0.686 | 0.706 |
| gps02 1 | 0.120 | 0.118 | 0.106 | 0.217 | 0.238 | 0.258 |
| gps02 3 | 0.055 | -0.017 | -0.119 | -0.115 | -0.125 | -0.159 |
| gps03 1 | -0.291 | -0.132 | -0.034 | -0.184 | -0.112 | 0.010 |
| gps03 2 | 0.201 | 0.237 | 0.200 | 0.054 | 0.056 | 0.079 |
| gps03 3 | 0.400 | 0.405 | 0.251 | -0.443 | -0.502 | -0.564 |
