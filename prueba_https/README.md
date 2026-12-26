# SoftModem · Control del cliente HTTPS

**La conexión por Monogoto sigue pendiente.** El equipo de desarrollo hizo un GET a [SKYNET Mail](https://example.invalid/mail/config-v1.1.xml) y recibió HTTP 200 con 935 bytes. Se comprobó la versión 1.1 del XML y el dominio del proveedor. El cuerpo público se guardó como referencia en `main/reference.xml`.

## Pruebas físicas

En tres arranques por COM4, el ESP32-S3 aceptó la referencia exacta, rechazó una modificación y un truncamiento, y bloqueó la operación sin sesión antes de iniciar HTTP. Cada arranque produjo cuatro aciertos y cero intentos HTTP. Las ventanas UTC de Monogoto se solapan y cada consulta devolvió cero eventos. Ver [ensayos.json](ensayos.json).

Este firmware de control se ejecuta sin radio y sin credenciales. Tras las pruebas se volvió a instalar y verificar el [experimento de radio de SoftModem](../radio/placa_retardo/). El GPS sigue en pausa.

## Qué falta para demostrar conectividad

El ejemplo [lte_sockets](../../NoModem/apps/lte_sockets/main/main.c) espera una dirección IP y usa DNS, UDP y TCP. El [README de NoModem](../../NoModem/README.md) describe una celda de laboratorio enlazada al núcleo del operador. Su [guía](../../NoModem/docs/sockets.md) advierte de una MTU de 80 bytes y de la lentitud de TLS. Un fallo HTTPS aislado no descarta una sesión de datos.

La aplicación de control llama a `config_client_fetch` con una sesión vacía. Falta integrar una interfaz de datos real del módem y su comprobación de vigencia. En una sesión autorizada, el cliente exige una única interfaz con IPv4, reloj inicializado, validación TLS, HTTP 200 y coincidencia del cuerpo completo. Comprueba la sesión antes del transporte, entre lecturas y al final. Las operaciones bloqueantes en curso pueden tardar hasta que devuelvan el control. Si cambia el XML público, habrá que verificarlo y actualizar la referencia.

Para el positivo se necesita correlacionar la petición de la placa con el registro del servidor y la sesión del operador en la misma ventana UTC. La página de referencia es estática y no emite un recibo único. Seguir el [protocolo de validación](../registro/VALIDACION-MONOGOTO.md) y repetir el control sin sesión tras la desconexión.

## Compilación

Desde una copia limpia de esta carpeta con ESP-IDF 5.5.3 activado, ejecutar `idf.py set-target esp32s3` y `idf.py build`. El archivo `bin/soft_e2e.bin` contiene solo la aplicación. La placa ensayada utiliza una partición de aplicación de 3 MiB en 0x10000. La tabla que genera este proyecto de control no forma parte de la prueba.
