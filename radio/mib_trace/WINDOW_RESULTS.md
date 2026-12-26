# Continuidad del MIB junto a la ventana

La normalización SSS empató con el método original en las dos tandas. Se adquirió una referencia firme en los 12 reinicios. La prueba anterior dio 0/18 firmes en el perfil principal, pero se hizo en otro momento y posición. No se puede aislar la causa del cambio.

## Comparación en placa

Se aplicó el [protocolo previamente definido](TRACK_PROTOCOL.md) sin cambiar track.bin (SHA-256 58B480B2650B9C1CCACD33ECC2F8BB26119B9C9535E63EC42AC840EBF97D1F60). Receptor pasivo con dos historiales de referencias y cuatro de MIB. Cada pareja usó las mismas muestras. El tercer lote correspondía solo con menos de dos adquisiciones firmes. Se recogieron las 288 oportunidades sin errores declarados. Los siguientes valores representan a cada método por separado, sin sumar las ramas.

|Medida|A|B|Total|
|---|---:|---:|---:|
|Oportunidades|144|144|288|
|Confirmaciones directas|133|135|268|
|Confirmaciones proyectadas|119|124|243|
|Sesiones con confirmación proyectada|6|6|12|
|Confirmación directa en posición 24|4|6|10|
|Confirmación proyectada en posición 24|2|6|8|

Las dos variantes aceptaron las mismas 284 referencias y rechazaron las otras cuatro por la prueba secundaria. Las posiciones proyectadas coincidieron en todos los casos. Hubo 281 lecturas directas válidas en 284 intentos y 255 proyectadas válidas en 258 intentos. Confirmar requiere otra lectura compatible en la misma rama. No hubo victorias ni derrotas entre métodos en las 12 sesiones.

## Pérdidas observadas

De las 45 oportunidades sin confirmación proyectada, 24 correspondieron a las dos referencias iniciales por reinicio, 12 a lecturas válidas todavía sin pareja, tres a decodificaciones sin MIB válido y seis a posiciones superiores a 640. Los cuatro cierres sin confirmación proyectada fueron A1, A2, A5 y A6, con posiciones previstas de 644, 653, 650 y 642. No se intentó decodificar esas ventanas. Esto identifica el límite inmediato del programa. No prueba que una captura recentrada hubiera tenido éxito ni establece la causa física del desplazamiento.

Las sesiones abarcaron entre 3,29 y 3,36 segundos de la primera a la última captura. La comparación describe esta condición de recepción, sin demostrar estabilidad prolongada ni descartar una diferencia en condiciones más débiles. El análisis retrospectivo anterior no forma parte de los denominadores de este ensayo.

## Evidencia

[Serie A](window_a.json) · [Serie B](window_b.json) · [Recuento detallado](window_report.log)

Para reproducir los recuentos desde esta carpeta con Python y pyserial se usan los siguientes comandos.

~~~powershell
python -B window_report.py
python -B window_gaps.py
python -B audit_track.py window_a.json window_b.json
~~~

Los registros contienen decisiones y tiempos relativos. Permiten reconstruir las ventanas y auditar los contadores. No contienen muestras ni el contenido de los mensajes para volver a ejecutar la decodificación.

Sol D verificó de manera independiente la integridad y el empate. No se cumplió el criterio de mejora repetida. Se verificó la aplicación de prueba en flash antes del ensayo y se restauró MicroCore con sus nueve módulos al terminar. La huella de la salva GPS se conservó.
