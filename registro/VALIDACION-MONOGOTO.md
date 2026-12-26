# Validación externa con Monogoto

**Estado pendiente.** El [ensayo local](README.md) acredita el alta en Open5GS y tráfico dentro del laboratorio. La aceptación del operador, la salida a Internet por su red y el uso comercial en Estados Unidos siguen sin confirmar.

## Protocolo de prueba

1. **Preparación.** Obtener de Monogoto autorización, método oficial y alcance del ensayo. Acordar un alias de perfil, una ventana UTC y un destino HTTPS controlado. Sin método autorizado, detener la prueba externa.
2. **Alta del operador.** Ejecutar el ensayo acordado con el cliente LTE propio. Solicitar al operador confirmación del resultado de autenticación contra su HSS y del alta, con hora UTC, alias, referencia de sesión e IP asignada. Si solo confirma autenticación, dejar pendientes el alta y los datos.
3. **Salida HTTPS.** Permitir Internet como transporte del enlace autorizado. Bloquear la salida directa del cliente por WiFi y cualquier otra ruta alternativa. Con la sesión de datos cerrada, verificar que el destino sea inaccesible. Abrir la sesión, enviar un evento de prueba único y conservar el recibo único del servidor con hora UTC y origen observado. Cerrar la sesión y repetir el control negativo con otro evento.
4. **Dictamen.** Correlacionar por UTC y alias la sesión y la IP confirmadas por el operador con el evento y su recibo. Si hay NAT, pedir al operador que vincule la sesión con la salida observada. Si falta esa correlación o funciona una ruta directa, dejar la salida HTTPS sin validar. Registrar cada resultado por separado y conservar solo evidencia anonimizada.

La autorización comercial en Estados Unidos requiere confirmación escrita aparte.
