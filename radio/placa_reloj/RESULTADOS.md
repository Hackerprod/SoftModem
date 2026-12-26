# Resultados del diagnostico de reloj

Se ejecutaron 12 ensayos principales (9, 12 y 16 rondas en dos frecuencias) y dos controles de 5 rondas. Los 14 comandos terminaron completos, `getThingEvents` devolvio 0 tras cada comando y el estado final fue Offline. Hubo 8/12 MIB confirmados en ensayos principales y 0/2 en controles. No se guardaron identificadores ni registros de dispositivo.

## Comparacion pareada

- Reloj SF5: 46 pares validos. B mejoro el error absoluto en 6 pares y empeoro en 40. La mediana de A-B fue -100 muestras (equivale a B-A +100). La referencia CRS no es perfecta; se observan outliers. No hay base para cambiar la politica.
- Hipotesis posterior: en 35/46 pares, el error absoluto de B quedo entre 130 y 145 muestras. El termino fijo de captura de 2100 ciclos equivale a 134.4 muestras. Los logs no conservan signo suficiente para atribuir causalidad; no se aplica correccion.
- CFO fino: 44 pares de coherencia; 24 mejoraron, 18 empeoraron y 2 empataron. Mediana de delta de coherencia +0.00241; maxima coherencia posterior 0.71922. El diagnostico usa las mismas muestras y no altera la decision CRS.
- CFI: sin evaluaciones, `cfi_sync=0` en todos los ensayos. No hay resultado CFI.

Ambos ensayos preliminares de diagnostico de memoria, separados de los 14 ensayos principales/controles, terminaron con `errors=12`, `last_error=-13`. El binario final se recompilo luego de reducir memoria y acumular contadores; no se atribuyen a este binario esos resultados preliminares.

El GPS se restauró una vez al final de la serie y se verificaron la aplicación y la tabla de particiones. Se observaron 9 fixes GPS y 0 errores GNSS. El fallback HTTP devolvio 200 con ACK 1.

La telemetria no modifico la decision CRS. Estos ensayos no demuestran causalidad de la hipotesis de 2100 ciclos y no evaluan CFI.

