# Contrato de SIM en memoria

Desde PowerShell en esta carpeta, ejecutar `.\probar.cmd` con MSVC x64 y el SDK de Windows instalados. El script localiza Visual Studio con vswhere y compila C11 con /W4 /WX. El resultado esperado es `PASS contrato offline lte_ue_sim`.

Se incluye directamente el encabezado público de NoModem en `../../NoModem/components/lte_ue/include/lte_ue.h`. El archivo sdkconfig.h local permite procesar sus macros. El doble implementa únicamente lte_ue_load_sim. Los datos ficticios se generan en memoria y no se imprimen.

El banco comprueba tamaños, IMSI decimal de 6 a 15 dígitos con terminador, copia independiente y transición de A a vacío mediante NULL antes de cargar B. Rechaza cambios durante actividad, espera de parada y reentrada durante el borrado. Una confirmación antigua se ignora. Al vencer la espera o fallar el borrado, el banco queda bloqueado incluso si llega confirmación tardía.

El bloqueo es una decisión del modelo local. La reentrada es determinista y no prueba exclusión entre hilos. El resultado cubre el encabezado y el doble, sin verificar el borrado físico ni ejecutar la biblioteca real, autenticación, firmware, COM, red o radio.
