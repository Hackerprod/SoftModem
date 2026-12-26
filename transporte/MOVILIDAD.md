# Movilidad con reloj virtual

Ejecutar desde esta carpeta con Python 3.10 o superior y la biblioteca estándar.

```powershell
python -B -m unittest -v test_movilidad
```

La prueba recorre seis casos. Cada corte comienza con la cola vacía en A. Se toma una muestra al inicio y luego cada 30 segundos hasta recuperar cobertura en B. El cliente cierra y reabre SQLite a mitad del corte. Si se llena la cola, se descarta la captura nueva.

| Capturas durante el corte | Minutos sin cobertura | Descartadas | Aceptadas sin vencimientos | Aceptadas con 3 vencidas |
|---:|---:|---:|---:|---:|
| 127 | 63,5 | 0 | 127 | 124 |
| 128 | 64 | 0 | 128 | 125 |
| 129 | 64,5 | 1 | 128 | 125 |

En B se fija el umbral en la hora de la primera o la cuarta captura. Solo vencen las anteriores al umbral. Cuando hay vencimientos, el servidor devuelve 410 y el cliente retira únicamente esos tres UUID. El primer lote aceptado se comprueba desde otra conexión al servidor. Se simula la pérdida del ACK cerrando el cliente antes de aplicarlo. En ambos reinicios se compara la FIFO completa por orden, UUID y bytes con las capturas originales.

Al volver a A se reenvía el lote desde disco y se comprueba que el cuerpo JSON y la respuesta coinciden con el primer envío. El ACK duplicado contra el lote original devuelve True sin cambiar la cola. Contra el lote siguiente devuelve False y también deja intactos los pendientes. Al terminar, la cola queda vacía y cada UUID generado pertenece a un único grupo entre aceptados, vencidos y descartados.

A y B representan acceso al mismo servidor. La recuperación se realiza sin nuevas capturas. El ensayo comprueba persistencia y confirmaciones de aplicación en archivos temporales locales. No mide tiempos de reconexión ni simula cambios de celda a nivel de radio. No usa red ni hardware GPS.
