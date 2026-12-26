# Autenticación SoftSIM propia (fase 1)

Módulo EPS-AKA escrito desde la norma (TS 35.206, TS 33.102 6.3 y anexo C.2, TS 33.401 6.1). No contiene código de NoModem. Ejecutar `.\probar.cmd` con Python, OpenSSL y MSVC x64. No usa red, radio, puertos COM ni claves reales.

## Archivos

| Archivo | Función |
|---|---|
| `aka.c`, `aka.h` | Milenage, control del contador SQN y guardado antes de responder |
| `aes128.c` | AES-128 sin tablas |
| `aka_nvs.c`, `aka_nvs.h` | Contador en NVS del ESP32-S3 |
| `perfil.py` | Importa el CSV de Monogoto y lo guarda cifrado con DPAPI. Nunca muestra claves |
| `pruebas/` | Vectores oficiales, segunda implementación en Python y banco en C |

## Qué está probado

- Los 20 juegos de TS 35.208 v17.0.0 (f1, f1*, f2, f3, f4, f5, f5* y OPc) en C y en Python por separado.
- 4000 retos aleatorios con saltos, desorden, repeticiones, MAC falsa y reinicios. Las dos implementaciones coinciden en decisión, RES, CK, IK y AUTS.
- 552 cortes durante la escritura del contador. Ningún reto respondido vuelve a aceptarse.
- Flash que falla, que dice guardar y no guarda, o con ambas copias dañadas. Varias SIM sin mezclar contadores.
- Siete errores introducidos a propósito son detectados, incluida la resta sin signo de `milenage_usim.c`, que rechaza retos válidos desordenados.
- Compila y enlaza para ESP32-S3 con ESP-IDF 5.5.3.

**Sin probar:** ejecución en la placa, NVS real, tiempo de respuesta, NAS y autenticación con una red.

## Uso

1. `nvs_flash_init`, `aka_nvs_open` y `aka_open` con Ki y OPc.
2. `aka_authenticate` por cada Authentication Request.
3. `aka_forget_challenge` al terminar cada conexión.

| Resultado | Respuesta NAS |
|---|---|
| `AKA_OK` | Authentication Response con `res` |
| `AKA_SYNC` | Authentication Failure, causa 21, con `auts` |
| `AKA_MAC` | Authentication Failure, causa 20 |
| `AKA_NOT_EPS` | Authentication Failure, causa 26 |
| `AKA_STORAGE`, `AKA_STATE_LOST` | No responder y registrar el fallo |

No llamar a `aka_reset_counter` automáticamente: renuncia a la protección contra repeticiones. No borrar la partición NVS al actualizar el firmware. Un solo hilo por instancia. NVS no está cifrado; guarda el contador, nunca claves.

La respuesta guardada se reutiliza solo si coinciden RAND y AUTN. TS 24.301 5.4.2.3 compara RAND.

## Perfil real

Cabecera del CSV de Monogoto: `ICCID 19 digits,ICCID 20 digits,IMSI 0,MSISDN,ki,opc`. APN `go.mono`.

    python -B perfil.py importar RUTA.csv
    python -B perfil.py listar

No copiar claves a Git, chats, registros ni argumentos de comandos. No cargar la misma SIM en dos equipos.

## Siguiente: fase 2, red simulada sin radio

1. Conectar este módulo al NAS propio y enviarlo por S1AP simulado a Open5GS, con IMSI 001/01 y las claves públicas del juego 1.
2. Usar srsUE por ZeroMQ con la misma SIM de prueba como control.
3. Casos: alta normal, contador atrasado y adelantado, reto repetido, MAC falsa, reinicio a mitad del alta y pérdida de la respuesta.
4. PASS: 50 altas seguidas con IP, incluidos 10 reinicios, y registros de Open5GS que coincidan con cada caso.

La SIM real se valida después en un módem certificado (fase 3). Transmitir con el ESP32-S3 queda limitado a laboratorio blindado o por cable, con celda propia y permiso escrito.
