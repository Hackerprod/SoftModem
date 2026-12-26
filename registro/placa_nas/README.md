# Registro NAS en ESP32-S3

Se ejecutó el código de registro en el chip, con una transcripción del abonado ficticio de Open5GS. Los tres arranques completaron siete pasos y nueve comprobaciones cada uno. Se midieron 22 524 bytes libres mínimos en la pila de la tarea y 371 188 bytes libres mínimos en el heap de 8 bits. Los resultados de UART y las consultas a Monogoto están en [ensayos.json](ensayos.json).

La secuencia compara las respuestas byte por byte con el intercambio de [prueba](../pruebas/transcripcion.txt), comprueba los eventos y estados del alta, los datos de la portadora y la vuelta a reposo tras la baja. El estado se crea en RAM en cada arranque. La prueba comprueba repetibilidad, sin medir persistencia ni tráfico real. La IP que procesa el cliente corresponde a la transcripción. No se abre una interfaz de datos ni se utiliza el perfil comercial.

Para compilar con ESP-IDF 5.5.3 desde esta carpeta, usa `idf.py -B build -D IDF_TARGET=esp32s3 build`. El proyecto referencia los componentes propios en sus carpetas originales. El binario guardado es solo la aplicación. La prueba física se hizo con UART0 a 115200 baudios.
