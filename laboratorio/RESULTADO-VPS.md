# Resultado del laboratorio LTE virtual en el VPS

El MME confirmó una alta de **srsUE**. El cliente propio superó su prueba NAS en memoria y aún tiene **cero altas verificadas** en la red virtual.

## Pruebas independientes

| Prueba | Resultado observado |
| --- | --- |
| Código propio con GCC 11.4.0 | `PASS NAS EPS simple en memoria` |
| Registro de srsUE con el perfil público de ejemplo del PLMN 001/01 | El MME confirmó `Attach complete`. El SMF y srsUE coincidieron en la dirección privada asignada, `10.45.0.2`. |
| Ping desde srsUE a `10.45.0.1` | 3 respuestas de 3 solicitudes. El tiempo medio de ida y vuelta fue de 126,617 ms. |

La medición de latencia corresponde únicamente al entorno virtual. La prueba en memoria se ejecutó por separado y no intervino en el registro de srsUE.

## Entorno y alcance

El anfitrión ejecutaba Ubuntu 24.04 en x86_64. El laboratorio usó una raíz temporal aislada de Ubuntu 22.04, con la interfaz local `lo` y un túnel interno. El núcleo de red usó Open5GS 2.8.0 y MongoDB 8.0.40. Se recompiló srsRAN 4G 22.10 para usar ZeroMQ 4.3.4 sin hardware de radio. No se instaló software en la placa.

Queda integrar el flujo NAS completo y S1AP, verificar el registro del cliente propio y completar la serie de 50 altas con 10 reinicios. La única alta de srsUE queda fuera de esa serie.

## Cierre del laboratorio

Tras la retirada se verificó que quedaban 0 unidades, 0 montajes, 0 procesos y 0 paquetes del laboratorio en el anfitrión. También se confirmó que SKYNET indicaba `ready=true`.

El kernel mantuvo cargado el módulo SCTP preexistente con 2 referencias. No se observaron endpoints ni asociaciones SCTP. No se forzó la descarga del módulo.
