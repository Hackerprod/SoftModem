# Fase referida a MIB confirmado

Se completaron seis órdenes iniciales, cuatro repeticiones previstas y dos controles. De 60 capturas principales SF0, 59 confirmaron PSS/SSS y seis produjeron un MIB válido. Ninguna orden reunió dos MIB coherentes. No se inició la comparación de paridad y los vectores vacíos representan ausencia de observaciones. No hubo errores ni eventos de Monogoto.

La prueba estaba diseñada para alternar SF0 y SF5 en tramas pares e impares según el MIB. Las cuatro rotaciones equilibran el orden de observación. El resultado es inconcluso para la paridad absoluta. El [ensayo posterior](../placa_relativa/README.md) usa una referencia local cuando falta confirmación de MIB.

Los registros se conservan en [ensayos.json](ensayos.json). Para reproducir el programa usa `overlay` sobre NoModem en la revisión `c47d28d62d4e1b0a96826e987c8fd857d81acecb`. Compila `apps/cell_scan` con ESP-IDF 5.5.3 para ESP32-S3. El binario contiene solo la aplicación.
