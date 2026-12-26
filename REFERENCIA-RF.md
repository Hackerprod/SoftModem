# Referencia de RF para el banco de PC

**Dictamen. Se recomienda aplazar la compra.** Un B210 podría servir como instrumento temporal conectado al PC para observar la señal de la placa. Quedaría fuera del microcontrolador y del dispositivo final.

## Alcance del equipo disponible

El inventario previo identifica Wi-Fi Intel AX211 en el PC y MicroCore encendido por USB en COM4 con módulos de recepción. Ninguno de esos datos acredita una medición independiente de la señal LTE de la placa. La máquina virtual solo cubre el intercambio digital.

En NoModem, [esp_sdr_tx.h](../NoModem/components/esp_sdr/include/esp_sdr/esp_sdr_tx.h#L34-L48) describe la reproducción de datos almacenados en bancos del DAC y la vuelta al modo de recepción. El nombre `tx_loop` no demuestra que la señal de RF emitida regrese al receptor ni que otro equipo pueda decodificarla.

## Variante pendiente de verificar

La [oferta SUOGOEST en Amazon](https://www.amazon.com/dp/B0H8YCH1C3) se observó a USD 214,88. El título indicaba XC7A75T y la descripción XC7A200T. La discrepancia deja sin identificar la FPGA de la unidad ofrecida. El precio y la ficha corresponden a la observación previa y no se verificaron de nuevo.

El [manual de la variante Artix-7](https://blog.opensourcesdrlab.com/archives/artix-7-usrp-b210-user-manual) indica que requiere una imagen específica para la FPGA. La [referencia de srsRAN 4G](https://docs.srsran.com/projects/4g/en/latest/app_notes/source/pi4/source/index.html) documenta un B210 en una configuración 2×2. Esa referencia no garantiza la compatibilidad de la variante anunciada.

Antes de reconsiderar la compra falta confirmar el acceso físico de RF de la placa, el aislamiento del banco y la compatibilidad de la unidad exacta con el software de medición y decodificación independiente. La evaluación debe distinguir una señal detectable de una trama LTE decodificada correctamente.
