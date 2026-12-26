# BUOY · Decisión del formato de control tras la adquisición

[Explicación del arranque de FOCAL](FOCAL_RESULTS.md) · [Preguntas y análisis fijados](FOCAL_PROTOCOL.md) · [Mensajes y comparación](FOCAL_WIRE.md)

Este ciclo conserva el problema de recepción, las medidas y los
criterios físicos de FOCAL. Los intentos de aquella imagen siguen
registrados como 0/2 y no se reemplazan. Astra A identificó un uso
sucesivo de memoria y Sol B confirmó que el último lector de los
candidatos de sincronización termina antes de entrar en read_cfi.

## Diferencia permitida

Mover solo los 960 bytes de la tabla del observador a la zona inicial
del arreglo anchors de 1152 bytes una vez terminada la selección.
En ese momento la selección ya está copiada por valor. El préstamo
se abre únicamente desde read_cfi. Antes de usarlo se limpia la vista
de bytes. No se accede a las anclas mediante una matriz de otro tipo.
Exigir acceso a la representación con unsigned char desde &anchors,
longitud y alineación correctas y último octeto 959. Mantener la
protección frente a dobles escrituras y a registros sin rellenar.

El informe puede ejecutarse aunque el barrido nunca comience. En tal
caso F1 debe quedar vacío y cerrar en error, sin reinterpretar restos
de anclas. Cerrar y limpiar también en fallos y antes del comando
siguiente. Se conserva la limpieza final del arreglo íntegro.
Comprobar casos de no adquisición, barrido parcial, comandos repetidos,
bordes y equivalencia de los paquetes sobre las entradas del banco
de integridad. Las pruebas de software son solo del instrumento.

No tocar el selector, ecualización, inicio ni ponderación. El archivo
dl_rar.c sigue idéntico al de FOCAL. Se conservan pss.c, las dos
reservas alineadas, la pila de recepción, la selección de anclas y
los tiempos de captura. Verificar la desaparición de la tabla
independiente en el ELF y la memoria que reporta el receptor al iniciar.
La hipótesis de memoria es que la placa podrá alcanzar READY y terminar
ambos controles con el espacio de las anclas reutilizado. No se infiere
de ello el estado exacto del asignador en la imagen anterior.

## Evidencia y decisiones físicas

Aplicar **todo** [FOCAL_PROTOCOL.md](FOCAL_PROTOCOL.md), incluidos los
contrastes de pilotos y dispersión, el margen, las agrupaciones por
calidad de sesión, la comprobación de valores negativos y las reglas
de discordancia. Se cambia la ubicación y la protección de la tabla
estática, no el formato de sus 192 mediciones ni las reglas de admisión.
Solo difusión pública de recepción pasiva en el ESP32-S3. Sin datos
de usuarios, identificadores, credenciales, contenido ni muestras
persistentes. Sin transmisión ni conexión. Salva GPS y MicroCore intactos.

1. Verificar la imagen nueva y los dos intentos previos fallidos, así
   como la reserva de 95 prefijos y 45 barridos, incluido el veto en
   TIDE. Cargar solo la aplicación BUOY. Dos controles en buoycheck,
   modos 23 e inversiones 00. Exigir 2/2 válidos, con los ocho sondeos,
   416 Y1, 192 C1 y 64 F1 verificados. Revisar pila, heap y bancos
   de trabajo. Si se veta uno, terminar el ciclo tras ambos.
2. Con ambos controles íntegros, abrir buoy_a en modos 2323 e
   inversiones 0011 y después buoy_b en 2323 e inversiones 1100
   cualquiera que sea el resultado de A. Sin reposiciones. Mismo
   binario y placa. Verificar la imagen antes de cada bloque.
3. Cada intento tiene ocho posiciones de calibración, 16 identidades
   y 80 comparaciones. Preservar exclusiones. Dos copias del mismo
   registro se contrastan entre sí y cuentan como una observación.
   Solo las 8/8 sesiones principales admitidas y al menos dos de ellas
   con discrepancia primaria ante máscara única habilitan un contraste
   físico posterior para comprobar si se recuperaría la asignación.
   Observar un candidato nunca basta para aceptar un SIB1.
4. Sol D verifica de manera independiente la imagen, la integridad de
   los registros y los resultados, distinguiendo el inicio, la decisión
   de control y la calidad de los símbolos tras ecualizar. Se mantienen
   los límites de 96/286 ocasiones tras calibración a intervalos de
   120 ms. Sin afirmación de continuidad a 40 ms o de sesión celular.
