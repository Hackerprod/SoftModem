# Registro NAS propio

`nas_ue.c` lleva al dispositivo desde la primera solicitud hasta tener IP: autenticación, seguridad, cifrado, APN, alta y baja. Usa `../autenticacion` y `../nas`. No contiene radio, hilos ni memoria dinámica. Compila y enlaza para ESP32-S3 (`enlace_s3`, unos 8 KB con la autenticación). **No se ha ejecutado en la placa.**

## Resultado del 22/12/2026

Red real Open5GS 2.8.0, PLMN 001/01, en una máquina virtual sin salida a Internet. `red.py` sustituye a la estación y a la radio: habla S1AP y GTP-U con el núcleo.

| Prueba | Resultado |
|---|---|
| Altas seguidas del cliente propio | 50 de 50, con 10 cortes de corriente. El MME confirma cada `Attach complete`, IP y M-TMSI |
| Validador `../laboratorio/evidencia.py` | `candidato_revision: true`, racha 50, reinicios 10 |
| Datos | Ping en cada alta y 20 envíos HTTPS de 32 eventos con la pila TCP de Linux |
| Clave de radio KeNB | Igual a la que entrega el MME en las 50 altas |
| Red hostil y averías | 14 casos: bits alterados, repeticiones, rechazos falsos, rebaja de seguridad, pérdida, resincronización |
| Sin red (`probar.cmd`) | Alta grabada octeto a octeto y 224 000 mensajes defectuosos |
| SoftSIM real de Monogoto | 10 de 10 contra ese mismo Open5GS |

La última fila prueba que el perfil es utilizable con este módulo. **No prueba que Monogoto o su operador lo acepten**, porque las claves del núcleo eran una copia de las de la SIM. El tráfico HTTPS lo transporta la estación simulada: falta el plano de datos propio (PDCP, RLC, MAC y capa física).

## Repetir

- Windows: `probar.cmd`.
- Laboratorio: copiar `SoftModem` a una máquina virtual Linux desechable con lo que indica `pruebas/laboratorio.sh` y ejecutarlo como root. Acepta `serie`, `fallos`, `trafico` o `todo`.

## Reglas de uso

- `serving_plmn` es el PLMN de la celda, no el de la SIM. En itinerancia difieren y con el equivocado falla toda la seguridad.
- Si la red libera la conexión sin `NAS_ATTACHED`, el alta ha fallado. Open5GS rechaza un APN erróneo con un mensaje sin proteger, y la norma obliga a ignorarlo.
- `NAS_LOCAL_ERROR` con `AKA_STATE_LOST` no se arregla reintentando ni poniendo el contador a cero de forma automática.
- El IMEI del ejemplo es de laboratorio. Un equipo real necesita uno asignado.

## Falta en este módulo

1. Temporizadores T3410, T3411 y T3402, con espera creciente según la causa de rechazo.
2. Actualización periódica (TAU, T3412), `Service Request` y aviso de la red. Sin ello solo sirve el ciclo alta, envío, baja.
3. EIA1 y EEA1 (SNOW 3G). La norma los exige y una red podría no ofrecer EIA2.
4. Guardar GUTI y contexto de seguridad entre conexiones para no enviar la IMSI cada vez.
