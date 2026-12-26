# Diagnostico de reloj SF5 para ESP32-S3

Este directorio contiene un overlay reproducible sobre NoModem en la revision `c47d28d62d4e1b0a96826e987c8fd857d81acecb`, un binario de aplicacion y las pruebas locales. El firmware mide sincronizacion LTE FDD de forma pasiva por UART0 a 115200. No usa SIM, NVS, PDCCH, PDSCH ni transmision.

## Medicion

Enviar `mib <kHz> <rondas>` por UART. Se reciben hasta seis capturas SF5 por ensayo. La comparacion A/B es pareada sobre la misma captura: A usa timing nominal y B aplica deriva estimada con anclas anteriores. La ultima ancla del PCI se reserva como holdout, no participa en el ajuste. Se requieren dos anclas previas y una retenida; la prediccion del holdout y la incertidumbre extrapolada deben quedar dentro de 40 muestras del decodificador. Los contadores `drift_excl_short`, `drift_excl_spread`, `drift_excl_holdout` y `drift_excl_unc` indican exclusiones.

El diagnostico PSS/SSS cuenta locks, CP, PSS fuertes y SSS identificadas en cada rama. Usa una estructura temporal en una funcion no inline y conserva cuatro contadores por rama. El diagnostico retorna antes de CFI4 y restaura CFO: no modifica la ruta de decision. `fine_pairs` informa coherencia anterior y posterior y delta CFO firmado calculado con las cuatro FFT sobre la misma captura.

## Pruebas

Desde esta carpeta:

```powershell
python overlay/apps/cell_scan/tests/clock_drift_test.py
python overlay/apps/cell_scan/tests/clock_c_test.py
```

Los casos incluyen deriva positiva, negativa y nula; intervalos desiguales; anclas de otro PCI; insuficientes; holdout con error aceptable y rechazado. La prueba de host extrae y compila la funcion C real de ajuste.

## Compilacion

Usar ESP-IDF 5.5.3 y aplicar `overlay` a una exportacion limpia de la revision indicada. La compilacion ejecuta `no_tx.cmake` como POST_BUILD. No se necesita placa para compilar.

## Limite de grabacion

`bin/cell_scan.bin` es solo la aplicacion. No contiene bootloader ni tabla de particiones. Verificar placa, tabla compatible, espacio y respaldo antes de grabar. No borrar toda la flash, no sustituir la tabla y no escribir la imagen en offset cero. Los archivos de licencia estan en `licencias/`. `SHA256SUMS` cubre los archivos empaquetados salvo el propio manifiesto.
