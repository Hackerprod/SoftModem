# SKYNET SoftModem

**LTE receiver research on the ESP32-S3** · Public broadcast reception · Experimental

The receiver can decode LTE broadcast information on the board, including the MIB and SIB1. Our goal is a bidirectional data link using the ESP32-S3 and a SoftSIM. Sustained reception, operator registration and a server round trip over this radio remain open.

[Latest field report](radio/mib_trace/STEP_RESULTS.md) · [Earlier milestones](radio/mib_trace/PROGRESS-SEVEN.md) · [Experiment index](radio/mib_trace/PILOTOS-RECEPCION.md) · [Source inventory](SOURCE-SHA256SUMS)

## What changed

| Question | Board evidence | Limit |
|---|---|---|
| Do pilots distinguish sessions with losses? | In [28 comparable restarts](radio/mib_trace/PILOT_SESSIONS.md), the 13 that recovered every pair had higher median late pilot coherence (0.57415 vs 0.49140) and lower equalized amplitude dispersion (0.35655 vs 0.38640). | Dispersion ignores sign. The original transmitted symbols are unknown. |
| Does updating the channel help? | [Channel updates at symbols 4 and 8](radio/mib_trace/CONFIRM_RESULTS.md) improved reads from 116 to 156 of 176 pairs, winning in all eight restarts. | A pair counts once if either opportunity succeeds. |
| Does reception last? | [Four 3.8-second runs](radio/mib_trace/CONFIRMHOLD_RESULTS.md) recovered 189 of 192 pairs. | Only 379 of 380 intervals met the 40 ms bound. Longer continuity remains unverified. |
| What happened with a new pilot update at symbol 7? | [SEVEN](radio/mib_trace/SEVEN_RESULTS.md) had three gains and three regressions, with 62 successful reads out of 80 for each path. | Only one of two technical controls was usable. The main experiment stayed closed. |
| Does distortion warn of an upcoming loss? | [LEAD](radio/mib_trace/LEAD_RESULTS.md) found higher early dispersion during failure in 7 of 8 comparable restarts using nominal timing, and one reading earlier in 5 of 8. | The earlier observation was an inconsistent predictor. |
| Does using symbol 4 earlier help? | [EARLY](radio/mib_trace/EARLY_RESULTS.md) ran twice on the board. The first control covered 14 of 16 groups. The second flagged calibration timing errors. | Neither control qualified. The eight planned restarts were never started, so the effect is unknown. |
| Why did calibration flag a timing error? | [STEP](radio/mib_trace/STEP_RESULTS.md) found 26 intervals of 40 ms and two of 120 ms across four restarts. Both long intervals matched a skipped scheduling opportunity. | The cause of the delay remains open. A separate restart missed assignments despite correct timing. |

## Run the public checks

Use Python 3.13 in a fresh virtual environment. The tests below use in-memory fixtures and do not access a serial port. Two tests need the local archive of measurements and are excluded from this command.

~~~shell
python -m pip install pytest pyserial
cd radio/mib_trace
python -B -m pytest -q -p no:cacheprovider step_host_test.py step_audit_test.py early_reader_test.py early_metrics_test.py lead_quality_test.py seven_metrics_test.py seven_reader_test.py --deselect=seven_reader_test.py::SevenReaderTests::test_history_revalidates_legacy_reservations_without_writing --deselect=step_audit_test.py::StepAuditTest::test_earlycheck_s1_is_read_from_disk_and_compared
~~~

The public command runs 41 checks. The [STEP report](radio/mib_trace/STEP_RESULTS.md) separates test fixtures from measurements on the board.

## Where to start

- [Physical receiver](radio/mib_trace/README.md) covers the receive chain and its dependencies. The experiment generators operate on pinned inputs, including the upstream research code described in each protocol.
- [Phase and timing](radio/mib_trace/FASE-RECEPCION.md) explains earlier paired experiments.
- [Pilot quality and capture timing](radio/mib_trace/SEVEN_BASELINE.md) compares the same samples across receiver variants and records exclusions.
- [Laboratory registration](registro/README.md) covers earlier network software work. Those results do not establish operator access.
- [Export scope and licensing](BACKUP.md) describes the public snapshot. Measurements, private identifiers, credentials and device images remain outside Git.

---

## Archivo de integración GPS

Los apuntes originales que siguen describen la fase de integración con el GPS y los bancos de software. El [informe de recepción](radio/mib_trace/PROGRESS-SEVEN.md) recoge los avances posteriores en la placa.

El objetivo propio de SKYNET-GPS es mantener la captura de posiciones durante los desplazamientos y entregar los eventos mediante reintentos y deduplicación por UUID en el servidor. Si se pierde una confirmación, el cliente puede transmitir el mismo evento varias veces. **La integración sigue pendiente.** La API de referencia exige una celda fija y el transporte HTTPS ensayado agota el presupuesto del enlace actual incluso con una sola posición.

Los bancos se ejecutaron offline con archivos locales, señales sintéticas y modelos en memoria, sin puertos COM, red ni credenciales reales. Por separado, el coordinador leyó el registro del GPS de producción por COM4 sin alterar el firmware.

### Qué demuestra cada banco

| Banco | Resultado | Límite |
|---|---|---|
| [Radio](radio/README.md) | El detector PSS/SSS recuperó identidad física de celda (PCI), modo dúplex, mitad de trama y tiempo en 24 casos sintéticos. Los 62 496 signos SSS coincidieron con la implementación de referencia. | En el [barrido de sensibilidad](radio/SENSIBILIDAD.md) a 6 dB y +3750 Hz, acertó 32 de 32 sin eco y 7 de 32 con eco largo. A ±7500 Hz omitió todos los casos ensayados. Falta demostrar adquisición en movimiento. |
| [Compensación del desplazamiento de frecuencia (CFO)](radio/CFO.md) | Con cinco correcciones entre −7500 y +7500 Hz, los aciertos exactos pasaron de 640 a 1249 sobre las mismas 1728 capturas sintéticas. No hubo falsas alarmas en 1728 controles de ruido ni en 1728 de PSS sola. | Los errores de tiempo pasaron de 4 a 18 y se perdieron 3 aciertos originales. Persistieron 461 omisiones. Falta evaluar deriva y canales reales. |
| [Periodicidad](periodicidad/README.md) | Las tres series mostraron concentración temporal frente a fases aleatorias, con p global de 0,025 por serie. | El centro ganador cambió en gps02. Falló la réplica estricta y la cadena de captura podría explicar la señal. No se identificó una red ni una frecuencia de origen. |
| [Contraste a 16 MS/s](contraste/README.md) | Al fijar la fase en la primera mitad y evaluarla en la segunda, seis centros de la ruta alterna pasaron en las tres series. Ninguno de la directa pasó. | Se reutilizaron las grabaciones. El centro alterno de 2626300 kHz falló en gps02. El desplazamiento espectral de −1000 kHz superó a sus vecinos en solo 3 de 7 vueltas. |
| [Interfaz SIM](interfaz/README.md) | Un doble de la API pública valida la copia de datos ficticios, el paso por estado vacío y el bloqueo ante fallos de borrado. | Quedan pendientes la concurrencia entre hilos, el borrado real y la autenticación. |
| [Registro NAS](registro/README.md) | El cliente propio completó 50 altas de 50 contra Open5GS real, con 10 cortes de corriente, y la SoftSIM real 10 de 10 en el mismo laboratorio. | La estación y la radio son simuladas. No demuestra que el operador acepte la SIM. |
| [Transporte](transporte/README.md) | Con MTU de 80 B, 20 subidas y 60 s, UDP guardó 160 de 160 eventos únicos en 44 sesiones. Ambas variantes HTTPS guardaron cero. | UDP requeriría una pasarela y protección autenticada de datos y respuestas. El ensayo TLS local midió bytes del saludo. La segmentación y los tiempos siguen siendo estimaciones. |

### Hipótesis de banda

La [matriz de frecuencias](radio/MATRIZ.md) compara ejemplos nominales con los perfiles guardados. Para B2/B25, una bajada de 1965 MHz por la ruta alterna pide un PLL de 2358 MHz, 5,13 MHz por debajo del centro de perfil más cercano. Para B30, una bajada de 2355 MHz por la ruta directa queda 8,13 MHz por debajo. Las subidas hipotéticas de 1885 y 2310 MHz quedan a 101,13 y 53,13 MHz de sus respectivos perfiles de PLL. En los cuatro puntos, WINDOW registró 0 de 4 lecturas activas. La proximidad de las bajadas no demuestra cobertura ni capacidad de transmisión.

### Restricciones de la copia local de NoModem

- [Conexión](https://github.com/jonathanmuller/NoModem/blob/c47d28d62d4e1b0a96826e987c8fd857d81acecb/components/lte_ue/lte_ue_api.c#L192-L198). La función `lte_ue_connect` rechaza cualquier combinación distinta de la frecuencia de bajada y el PCI compilados y un ancho de 10 MHz. Detectar otra celda resulta insuficiente para cambiar de enlace.
- [Configuración NAS](https://github.com/jonathanmuller/NoModem/blob/c47d28d62d4e1b0a96826e987c8fd857d81acecb/components/lte_ue/s3_lte_nas.h#L80-L84). El APN admite hasta 14 caracteres según el encabezado. Vacío por defecto, se omite para que la red lo determine. La [banda predeterminada](https://github.com/jonathanmuller/NoModem/blob/c47d28d62d4e1b0a96826e987c8fd857d81acecb/components/lte_ue/s3_lte_nas.h#L213-L216) es la 1.
- [Capacidades anunciadas](https://github.com/jonathanmuller/NoModem/blob/c47d28d62d4e1b0a96826e987c8fd857d81acecb/components/lte_ue/s3_lte_dl.c#L731-L746). El codificador acepta una única banda entre 1 y 64, declara categoría 1 y escribe `halfDuplex FALSE`. B66 queda fuera del rango. Hay que medir si transmisión y recepción pueden funcionar simultáneamente antes de declarar esa capacidad.
- [Sesión](https://github.com/jonathanmuller/NoModem/blob/c47d28d62d4e1b0a96826e987c8fd857d81acecb/components/lte_ue/s3_lte_attach.h#L168-L171). Hay espacio para 20 registros de subida y un límite de 60 000 ms. Los [temporizadores de 16 bits](https://github.com/jonathanmuller/NoModem/blob/c47d28d62d4e1b0a96826e987c8fd857d81acecb/components/lte_ue/lte_ue_priv.h#L269-L270) exigen que el plazo más 2000 ms quepa en 65 535 ms. Ampliar la duración requiere revisar los contadores.
- [MTU](https://github.com/jonathanmuller/NoModem/blob/c47d28d62d4e1b0a96826e987c8fd857d81acecb/components/lte_ue/include/lte_ue.h#L143-L144). Los 80 B dejan 52 B útiles para UDP o 40 B para TCP sobre IPv4 sin opciones. El [registro de reenvío](https://github.com/jonathanmuller/NoModem/blob/c47d28d62d4e1b0a96826e987c8fd857d81acecb/components/lte_ue/lte_ue_api.c#L266) también limita la suma de MTU y cabecera PDCP mediante desplazamientos de 8 bits.
- Imagen GPS guardada. La CPU está configurada a 160 MHz y FreeRTOS a 100 Hz. El [perfil LTE](https://github.com/jonathanmuller/NoModem/blob/c47d28d62d4e1b0a96826e987c8fd857d81acecb/components/lte_netif/sdkconfig.lte) selecciona 240 MHz y 1000 Hz. Su temporización presupone 240 ciclos por microsegundo. Hay que verificar plazos y consumo con ambas cargas activas.

### Hipótesis adicional para HTTPS

¿Bastaría ampliar la MTU a 128 B manteniendo 20 subidas y 60 s por sesión? El [simulador](transporte/transporte.py) parte de 32 eventos atrasados, añade 128 más a razón de uno cada 30 s durante 64 minutos y descarta las respuestas 1, 4 y 12 cuando se producen. Usa los tamaños TLS predeterminados del modelo.

| Eventos por solicitud | Guardados únicos | Pendientes | Descartados | Repetidos recibidos | Subidas | Sesiones |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 160 | 0 | 0 | 3 | 2608 | 163 |
| Hasta 32 | 0 | 128 | 32 | 0 | 2784 | 140 |

Con 88 B útiles por segmento TCP, el JSON inicial de 6238 B requiere al menos 71 subidas antes de contar cabeceras y TLS. La cola se llena al reintentar ese lote. El envío individual sí cabe en el modelo y el servidor elimina los duplicados por identificador. **La MTU de 128 B es hipotética** y el coste de 163 sesiones requiere medir consumo y latencia.

Para reproducir desde esta carpeta en PowerShell con Python 3.10 o posterior, ejecutar

```powershell
Push-Location transporte
try {
    python -B -c "from transporte import Link, simulate; print(simulate('https1', Link(mtu=128), backlog=32, losses=(1,4,12))); print(simulate('https', Link(mtu=128), backlog=32, losses=(1,4,12)))"
} finally {
    Pop-Location
}
```

### Estado de las validaciones

1. Probar el receptor con vectores independientes, deriva de frecuencia y cambios de celda conocidos. Medir errores de PCI, tiempo de recuperación y falsos positivos en controles de captura.
2. [Movilidad en reloj virtual](transporte/MOVILIDAD.md). Se validaron persistencia, reintentos y deduplicación en seis casos con reinicios y pérdida de confirmación. Con la cola inicialmente vacía y una captura cada 30 s, se conservaron 128 eventos durante 64 minutos. La captura 129 se descartó. En los casos con vencimientos, la respuesta 410 retiró solo los tres UUID vencidos. Queda pendiente medir la reconexión y la reselección de celda con capturas nuevas durante la recuperación.
3. En un banco aislado, medir simultaneidad de radio, plazos de CPU, memoria y energía por evento confirmado. Validar fragmentación, reenvíos y límites de sesión antes de elegir MTU y tamaño de lote.
4. Antes de cualquier prueba de servicio, confirmar con el proveedor el perfil, APN, bandas, cobertura y movilidad permitida. El contrato local de SIM no demuestra compatibilidad con un operador.

Como referencias para esa revisión quedan [Monogoto SoftSIM](https://docs.monogoto.io/getting-started/sim-cards/softsim), [ETSI TS 36.101 sobre bandas](https://www.etsi.org/deliver/etsi_ts/136100_136199/136101/15.11.00_60/ts_136101v151100p.pdf#page=44) y [ETSI TS 36.211 sobre sincronización](https://www.etsi.org/deliver/etsi_TS/136200_136299/136211/14.07.00_60/ts_136211v140700p.pdf).
