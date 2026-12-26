# Radio LTE en simulacion

Desde SoftModem/radio con Python 3 y NumPy ejecutar en PowerShell

```powershell
python -B matriz.py | Set-Content -Encoding ascii MATRIZ.md
python -B -m unittest -v test_lte_sync
```

[Matriz](MATRIZ.md) usa solo barrido01/meta.json y serie01 y serie02/perfil.json de investigacion-gps-l1/relaciones. A 1965 MHz el PLL solicitado queda 5.13 MHz por debajo del centro alterno de 2363.13 MHz. Ninguno de los cinco desplazamientos de perfil coincide exactamente. Las pendientes alternas de -0.84 a -0.82 son cercanas a -5/6 y las directas a -1. Son ajustes de perfiles, sin identificar el origen de las lineas.

La prueba aislada recupera PCI, duplex, mitad de trama e indice de la primera muestra util PSS a 1.92 MS/s. Con FFT de 128 y CP normal de 9 muestras (10 al comienzo del slot), los inicios utiles SSS y PSS distan 137 muestras en FDD y 412 en TDD. La SSS corresponde a subtrama 0 o 5 y la PSS TDD a 1 o 6. Se dejan vacios los simbolos intermedios.

Pasaron 24 casos con ruido gaussiano a 6 dB, fase comun y retardo variable, 32 controles de ruido, silencio, recortes y unicidad de 1008 SSS. El umbral de correlacion normalizada 0.65 es experimental. Generador y detector comparten secuencias. Falta validar con trafico y deriva variable en el tiempo. No se usan dispositivos.

Referencias para [bandas, TS 36.101 tabla 5.5-1](https://www.etsi.org/deliver/etsi_ts/136100_136199/136101/15.11.00_60/ts_136101v151100p.pdf#page=44) y [sincronizacion, TS 36.211 apartado 6.11](https://www.etsi.org/deliver/etsi_TS/136200_136299/136211/14.07.00_60/ts_136211v140700p.pdf).

## Sensibilidad sin cambiar el detector

Desde esta carpeta ejecutar en PowerShell

```powershell
python -B sensibilidad.py | Set-Content -Encoding ascii SENSIBILIDAD.md
```

[Resultados por escenario](SENSIBILIDAD.md). Se repiten ocho casos por combinacion de duplex y mitad, con PCI y fase aleatorios, retardo inicial de 1 a 500 muestras y ruido gaussiano complejo referido a la potencia del trayecto directo. Se aplica un desplazamiento constante despues de sumar un eco de fase aleatoria. El corto tiene amplitud 0.65 y retardo de 2 a 8 muestras. El largo tiene amplitud 0.90 y retardo de 12 a 24 muestras. Cambian amplitud y retardo juntos. El acierto exige tiempo exacto del camino directo, PCI, duplex y mitad.

A 6 dB y +3750 Hz hubo 32, 30 y 7 aciertos de 32 para directo, corto y largo respectivamente. A ambos signos de 7500 Hz se omitieron todos. No hubo falsos positivos en estos controles pareados. Las filas comparten ruido y casos, por lo que no representan ensayos independientes.

Se contrastaron aparte los 504 PCI y ambas mitades con cs_sss_values de NoModem/apps/cell_scan/main/sss.c. MSVC 2022 x64 en modo C11 compilo temporalmente solo msequences y cs_sss_values con una rutina de comparacion. Para cada PCI y mitad h se compararon los 62 signos de cs_sss_values(PCI/3 entero, PCI modulo 3, h, salida) con sss(PCI, h). Coincidieron los 62496 signos. Este contraste valida la concordancia de las secuencias SSS entre implementaciones.
