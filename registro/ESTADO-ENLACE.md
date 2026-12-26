# ESP32-S3 y SoftModem | Estado de las pruebas

## Resultado

El ESP32-S3 pudo registrarse en Open5GS y confirmar en el servidor tres respuestas UDP distintas. El cliente se ejecutó en la placa. El cable USB y la estación simulada siguen sustituyendo el tramo de radio. El ensayo no usó una suscripción comercial.

| Tramo | Evidencia | Límite |
|---|---|---|
| [Recepción física](../radio/mib_trace/DUAL_RESULTS.md) | 485 de 487 intervalos de hasta 40 ms. Los otros dos superaron la meta en tres ciclos de CPU. 51 SIB1 válidos de 516 capturas. | Cadencia dentro de ráfagas. |
| [Registro grabado y UDP](placa_ip/README.md) | 19 de 24 arranques. La placa descartó 57 respuestas inválidas. | Cinco errores de lectura serie antes de observar paquetes. |
| [Registro en vivo](placa_live/README.md) | Cinco altas y cinco asignaciones IPv4 en el núcleo de laboratorio. Tres intercambios correctos y dos controles negativos. | Perfil sintético, red aislada y transporte UART. |
| [Compatibilidad de mensajes](frame_budget/README.md) | Alta inicial idéntica en 24 combinaciones. Cuatro respuestas y una baja compatibles con el presupuesto evaluado. | Comprobación de formato en memoria. |

## Qué separa este banco de la conexión solicitada

La prueba por USB une el cliente con la estación simulada mediante dos rutas. Una lleva mensajes NAS. La otra lleva paquetes IPv4. El banco carece de una estación que reciba por radio lo que sale del ESP32-S3 y devuelva una respuesta correlacionada. El receptor de difusión no cumple ese papel.

Para atribuir el éxito al enlace celular harían falta recepción independiente del ascendente en un entorno autorizado, alta confirmada, asignación IP y un intercambio con el servidor sin ruta alternativa. La aceptación del perfil por Monogoto requeriría evidencia adicional del proveedor. Las mediciones de laboratorio no permiten inferirla.

Se conservó la copia del GPS. Al terminar la prueba física se restauró y verificó la partición de MicroCore y se cargaron los nueve módulos originales.


