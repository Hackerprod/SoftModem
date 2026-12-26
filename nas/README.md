# Autenticacion EPS NAS simple en memoria

Ejecutar `probar.cmd` con Visual Studio y herramientas MSVC x64 instaladas.
El script compila en C11 con /W4 /WX y ejecuta las pruebas locales.

`nas_auth_handle` recibe una SIM abierta y una PDU EMM simple Authentication
Request de 36 octetos en un buffer distinto de la salida. Admite KSI asignado
y bits de reserva a cero. El llamador conserva la SIM durante la conexion,
usa un solo hilo y llama a `aka_forget_challenge` al terminar la conexion o
a `aka_close` al cerrar la instancia. La persistencia depende de aka_storage_t.

El resultado conserva el codigo de AKA. La longitud indica si hay PDU.
Segun [TS 24.301, 5.4.2 y 8.2](https://www.etsi.org/deliver/etsi_ts/124300_124399/124301/10.04.00_60/ts_124301v100400p.pdf),
el exito devuelve Authentication Response con RES. Authentication Failure
lleva causa 20 para MAC, 26 para AMF sin separacion EPS o 21 para
sincronizacion con AUTS. Los errores internos y formatos fuera del subconjunto
dejan longitud cero. El adaptador nunca reinicia el contador.

## Referencias de prueba

- [TS 35.208, juego 1](../autenticacion/pruebas/ts35208.txt) aporta K, OPc,
  RAND, SQN, AMF, f1, f2 y f5. AMF b9b9 ya tiene el bit EPS. El SQN
  ff9bb4d0b607 supera el salto inicial AKA_DELTA al separar los cinco bits
  IND. Con almacenamiento vacio se espera causa 21 y SQN_MS cero.
- Para el exito se mantiene ese RAND con SQN 000000000027 y se recalcula
  AUTN. Es una variante sintetica. RES coincide con f2 del juego 1. La
  retransmision en la misma instancia conserva la respuesta sin escribir.
  Al reabrir, SQN_MS vale 000000000027 y corresponde causa 21.
- Las PDU esperadas son literales de prueba, montadas segun TS 24.301.
  Los valores adicionales se calcularon fuera del adaptador con
  [referencia.py](../autenticacion/pruebas/referencia.py) y OpenSSL.
  Para AUTN se concatena SQN XOR AK, AMF y MAC-A. Para AUTS se concatena
  SQN_MS XOR AK* y MAC-S calculada con AMF 0000 y SQN_MS. El caso sin
  separacion usa AMF 0000 con MAC-A recalculada.

El almacen de ensayo de dos copias sobrevive al cierre de la SIM en el
mismo proceso. No se prueba persistencia en disco, transporte, radio,
NAS protegido ni integracion con una red.

## Prueba de enlace 2A para ESP32-S3

**No cargar esta prueba al GPS.** Es un proyecto de enlace sin firmware
operativo. No accede a la SIM, la radio ni la red. La funcion app_main
solo referencia nas_auth_handle con entradas nulas para que el enlazador
resuelva el adaptador y AKA. Las pruebas de comportamiento se ejecutan
por separado con probar.cmd.

Desde una consola ESP-IDF 5.5.3 activada, en SoftModem/nas, ejecutar en
PowerShell con una ruta de salida corta, nueva y fuera del repositorio.
Se puede cambiar la unidad y el nombre de salida.

```powershell
Set-Location enlace_s3
idf.py -B D:\nas2alink -DIDF_TARGET=esp32s3 build
```

El proyecto resuelve los componentes nas y autenticacion respecto de
enlace_s3. La salida de CMake y sdkconfig quedan en el directorio de
compilacion. Verificar que el proceso termina con codigo cero y genera
nas_enlace.elf y nas_enlace.map. El mapa debe incluir nas_auth_handle
y aka_authenticate. Terminar aqui, sin ejecutar comandos de grabacion.
