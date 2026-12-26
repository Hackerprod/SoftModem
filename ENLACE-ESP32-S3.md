# Estado del enlace SoftModem en ESP32-S3

**Registro de Monogoto pendiente.** La línea figura activa, pero sin registro ni sesión en el APN. La consulta final del operador devolvió cero bytes en las últimas 24 horas. No se usaron claves comerciales en el banco ni se transmitió por radio a una red pública.

## Evidencia en la placa

| Ensayo | Resultado |
|---|---|
| [Registro NAS](registro/placa_nas/README.md) | Tres arranques, 27 comprobaciones. La transcripción ficticia de Open5GS se procesa correctamente. |
| [Predictores temporales](radio/placa_operativo/README.md) | Seis órdenes con MIB confirmado de 12 principales. Sin referencias independientes en 36 capturas SF5. |
| [Decodificador CFI](radio/banco_cfi/README.md) | En muestras sintéticas, 9/9 aciertos con error de inicio de 0 o ±6 y 0/6 a ±135. |
| [Control SF0](radio/placa_pares/README.md) | Seis MIB válidos sin bloqueo del prefijo cíclico. No puede usarse el bloqueo como único indicador de señal. |
| [Paridad según MIB](radio/placa_fases/README.md) | Seis lecturas individuales en diez órdenes principales, sin confirmación doble. No se estableció paridad absoluta. |
| [Alternancia relativa](radio/placa_relativa/README.md) | 32/32 referencias SF0 y 0/32 SF5 en las cuatro posiciones. Esta imagen queda en la placa. |

Las consultas acumulativas de eventos de Monogoto se hicieron después de cada ejecución. El intervalo desde 2026-12-22 20:41:44 UTC hasta 21:03:33 UTC devolvió cero eventos. No se suman ventanas solapadas.

## Qué falta para una conexión real

El receptor experimental, el cliente NAS y el [cliente HTTPS](prueba_https/README.md) se probaron por separado. El programa de la placa no implementa una interfaz LTE conectada. El ensayo anterior de Open5GS sustituía la estación y la radio por software. Falta un enlace de acceso que transporte señalización de registro y datos entre el chip y el operador. La autenticación local no demuestra autorización del operador, establecimiento de una portadora o entrega IP.

La [referencia NoModem](../NoModem/README.md) usó una celda de laboratorio conectada al núcleo comercial. La [documentación de Monogoto](https://docs.monogoto.io/private-networks/intro/getting-started) describe redes privadas con estación base. No se encontró en la documentación ni en las operaciones de lectura de esta cuenta una vía habilitada para conectar el cliente propio directamente al núcleo por software sin estación. Esto no descarta una opción que Monogoto deba aprovisionar.

Para continuar sin hardware adicional hay que confirmar con el proveedor si ofrece un entorno de acceso autorizado por software para el perfil adquirido y si incluye datos IP. Un simulador remoto permitiría probar el núcleo, pero no acreditaría la radio del chip. La validación final requiere sesión del operador, petición de la placa por esa interfaz y respuesta correlacionada con el servidor, sin rutas alternativas. Ver [protocolo](registro/VALIDACION-MONOGOTO.md).
