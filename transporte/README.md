# Transporte GPS en reloj virtual

Ejecutar desde esta carpeta con Python 3.10 o superior. El simulador y las pruebas solo usan la biblioteca estándar.

```powershell
python -B -m unittest -v
python -B transporte.py
```

## Resultado

Siete pruebas superadas. El ensayo comienza con 32 capturas atrasadas y suma 128 más, una cada 30 s durante 64 minutos. Se pierden las respuestas de aplicación 1, 4 y 12. Cada fila muestra eventos únicos persistidos de los 160 generados.

| MTU / subidas / segundos | UDP individual | HTTPS individual | HTTPS hasta 32 |
|---|---:|---:|---:|
| 80 / 20 / 60 | 160 | 0 | 0 |
| 80 / 8 / 60 | 160 | 0 | 0 |
| 80 / 20 / 12, subida de 2 s | 160 | 0 | 0 |
| 80 / 100 / 180 | 160 | 104 | 0 |
| 160 / 100 / 180 | 160 | 160 | 160 |

En la primera fila UDP consumió 165 subidas en 44 sesiones. Los tres ACK perdidos y dos cortes produjeron cinco reenvíos sin duplicar filas. HTTPS agotó el presupuesto durante el POST, después de completar el saludo TLS, dejó 128 pendientes y rechazó 32 capturas por cola llena. Con 100 subidas y MTU 80, el lote inicial sigue siendo demasiado grande. La última fila muestra el efecto de ampliar la MTU manteniendo ese presupuesto.

## Supuestos y límites

- [Firmware](../../firmware/main/) como referencia del formato y la cola. SQLite simula los dos extremos. La respuesta 200 confirma IDs tras guardar el lote. Un 410 registra solo los IDs vencidos y deja los restantes para reintento. Se prueba aparte con un umbral de tiempo sintético, reinicio, respuestas parciales o inválidas y fallo transaccional.
- [Límites de referencia](../../NoModem/docs/sockets.md) para la primera fila. Los demás perfiles son hipotéticos. Se permite enviar el último paquete de la cuota y se corta antes de recibir su respuesta. Se asumen 1 s por subida, 0,2 s por bajada, 5 s de reconexión y reintento fijo de 2 s. El firmware real aumenta la espera entre fallos. La simulación aplica el mismo reloj a ambos sentidos.
- IPv4 sin opciones. UDP dispone de 52 B a MTU 80. El formato experimental ocupa 44 B con versión, UUID, tiempo Unix, coordenadas a 8 decimales, velocidad, rumbo y HDOP en centésimas y satélites. El ACK ocupa 18 B con estado y UUID. Solo cubre muestras completas. Requeriría una pasarela y protección autenticada de datos y respuestas antes de usarlo fuera del simulador. Los 8 B libres no demuestran que quepa esa protección.
- HTTPS abre TCP por solicitud con dos subidas y una bajada iniciales. Segmentos de subida de 40 B a MTU 80. En bajada se usa el MSS de 1400 B anunciado por [lte_netif.c](../../NoModem/components/lte_netif/lte_netif.c#L138-L162). Costes TLS supuestos de 512 B de cliente, 2048 B de servidor y 80 B de cliente, con un ACK de subida por cada dos segmentos recibidos, redondeando hacia arriba. Se añaden 22 B por registro de aplicación, cabecera HTTP de petición calculada y 96 B de cabecera de respuesta. El JSON de prueba ocupa 224 B para un evento y 6238 B para 32. Se omiten cierre, reanudación, retransmisiones TCP y coste de ACK de bajada de los datos salientes.
- Son resultados del modelo. No se utilizaron red, radio, puertos serie, credenciales reales ni código de NoModem.

## Contraste local con TLS 1.3

Ejecutar `python -B tls_local.py` con cryptography 44.0.3. El cliente usa ssl.MemoryBIO y el servidor usa las funciones BIO de OpenSSL expuestas por esa versión de cryptography. El certificado ficticio de gps.invalid y su clave se generan y usan en memoria. El cliente valida el certificado. Se excluyen los tickets posteriores al saludo.

| Vuelos en bytes, cliente / servidor / cliente | Subidas hasta completar TLS | Hasta enviar POST de un evento | Con ACK final |
|---|---:|---:|---:|
| Supuestos 512 / 2048 / 80 | 18 | 29 | 30 |
| Medición local 245 / 700 / 80 | 12 | 23 | 24 |

El cliente local usó OpenSSL 3.0.15. La firma efímera puede variar ligeramente el vuelo del servidor. Solo se midieron los vuelos TLS. La segmentación, la petición y los ACK siguen siendo estimaciones. Ambos perfiles agotan las 20 subidas durante el POST. Un vuelo de servidor de 2048 B ocupa dos segmentos de bajada y requiere un ACK ascendente bajo el supuesto de ACK diferido.
