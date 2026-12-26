# CFI público en ESP32-S3

El receptor usa UART0 a 115200 baudios. Recibe sincronización LTE, PBCH y PCFICH de FDD con prefijo normal. No usa SIM, SIB, PDCCH, PDSCH, NVS ni transmisión de radio. El comando ASCII termina en LF.

`mib <kHz> <rondas>` admite 1840000 a 2780000 kHz y de 1 a 16 rondas de seis capturas. Esperar `READY` al inicio y una línea `MIB` o `ERR` antes de otra orden.

- `pss` y `sss` cuentan capturas fuertes. `matches` indica la frecuencia de aparición del grupo elegido. `cfo_hz` promedia su desfase y solo tiene sentido si hay coincidencias.
- `real_cell` resume la comprobación PSS a 40 MS/s. `pass` indica al menos una coincidencia, `miss` ninguna entre las sondas válidas, `error` ninguna sonda válida y `skip` ausencia de candidato. Es independiente del PBCH. Un MIB confirmado sin esta coincidencia puede proceder de una imagen espectral.
- `attempts` cuenta decodificaciones a 16 MS/s en hasta seis oportunidades de subtrama cero. `precise` cuenta los ajustes CRS aceptados. La corrección del oscilador es temporal. Si falla el ajuste CRS se descarta su estimación y se usa el residual de la corrección PSS.
- `crc` cuenta aciertos y `valid` los que tienen campos permitidos. `confirmed=1` exige dos capturas distintas en la misma sintonía y sincronización, con ancho, puertos y PHICH iguales y avance temporal de SFN cada 10 ms módulo 1024. Solo entonces se informan `nprb` y `ports` distintos de cero.
- `errors`, `last_error`, `elapsed_ms` y `stack` indican incidencias, último código, duración y mínimo de pila libre en bytes. No se imprimen identificadores, SFN ni muestras.

## Evaluación de CFI

El receptor intenta seis capturas de 16 MS/s únicamente si se confirma el MIB con 50 PRB, cuatro puertos y al menos un acierto PSS a 40 MS/s. Usa el SFN confirmado para ubicar la subtrama 5 de tramas pares y salta periodos completos de 20 ms si el procesamiento se retrasa.

- `cfi_cap` cuenta capturas completas. `timing_ok` exige un desplazamiento corregido de 0 a 40 microsegundos. `sync_error` cuenta errores del sincronizador y coherencias no finitas. `sf5_count` cuenta las sincronizaciones válidas que corresponden a la subtrama 5.
- `coh_max` y `coh_mean` resumen esas subtramas. Si no hay ninguna, ambos campos valen cero. Sobre ese mismo conjunto, `coh_ok` exige coherencia de al menos 0,8, `cp_ok` exige una diferencia inferior a 40 muestras respecto al ajuste del prefijo cíclico, `nominal_ok` menos de 80 muestras respecto al inicio previsto y `cfo_ok` un desfase finito. Las muestras se expresan en la escala del decodificador de 15,36 MS/s. Los cuatro contadores son independientes.
- `cfi_sync` cuenta evaluaciones completadas tras superar los cuatro controles. Se estiman los canales con CRS de los símbolos 0 y 1 del slot 10. Se recorren cuatro REG en orden circular. Cada REG combina los pares de puertos 0 y 2, luego 1 y 3 mediante SFBC y FSTD.
- Se compara la correlación normalizada de los 32 bits blandos con tres palabras válidas y la reservada. Gana una palabra válida con puntuación de al menos 0,80 y margen mínimo de 0,35 frente a la siguiente. Son criterios de este ensayo. `cfi_peak` y `margin` describen la mayor puntuación observada y su margen, incluso si se rechazó.
- `neg_hits` y `neg_peak` aplican el mismo cálculo a las mismas muestras con la secuencia de subtrama 6. Cada acierto de control invalida la observación. `cfi_reject` cuenta descartes tras la evaluación. Su suma con `cfi1`, `cfi2` y `cfi3` debe coincidir con `cfi_sync`. Si `cfi_sync` es cero no hay evidencia sobre el CFI.

Desde esta carpeta, ejecutar `python overlay/apps/cell_scan/tests/cfi_reference.py` con Python 3. La prueba independiente en frecuencia cubre los tres valores, palabra reservada, ruido, secuencia incorrecta, los seis desplazamientos y cruce del borde de banda. Evalúa el modelo matemático. La ejecución del firmware y la recepción por radio requieren una placa.

## Compilación en PowerShell

Desde esta carpeta, con Git y ESP-IDF 5.5.3. La copia temporal conserva intacto [NoModem](https://github.com/jonathanmuller/NoModem). El overlay es específico de esta aplicación.

```powershell
$paquete = (Get-Location).Path
$repo = (Resolve-Path '../../../NoModem').Path
$rev = 'c47d28d62d4e1b0a96826e987c8fd857d81acecb'
$tmp = New-Item -ItemType Directory (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
git -C $repo archive --format=zip --output="$tmp/src.zip" $rev apps components third_party LICENSE
if ($LASTEXITCODE) { throw 'Fallo al exportar' }
Expand-Archive "$tmp/src.zip" "$tmp/src"
Copy-Item "$paquete/overlay/*" "$tmp/src" -Recurse -Force
Set-Location "$tmp/src/apps/cell_scan"
$env:IDF_TOOLS_PATH = 'D:\ProgramFiles\Espressif\tools'
& 'D:\ProgramFiles\Espressif\esp-idf-v5.5.3\export.ps1'
python "$env:IDF_PATH/tools/idf.py" build
if ($LASTEXITCODE) { throw 'Fallo la compilacion' }
Get-FileHash build/cell_scan.bin
```

El enlace ejecuta `no_tx.cmake`. Con `xtensa-esp-elf-nm build/cell_scan.elf` se puede verificar la presencia de `esp_sdr_mib_decode` y `esp_sdr_cfi4` y la ausencia de entradas `esp_sdr_tx_`, `esp_sdr_dac_` y `esp_sdr_si_`. El controlador RX llama a `force_txon_mode(0,0,0)` para apagar TX. Los símbolos `pusch_arena_*` gestionan memoria temporal compartida del decodificador.

Prueba opcional de coherencia desde la misma carpeta de compilación en una consola de desarrollador de Visual Studio con MSVC.

```powershell
cl /std:c11 /I main /I build\config /I ..\..\components\lte_phy\include /Fo:build\confirmation.obj /Fe:build\confirmation.exe tests\confirmation_test.c
if ($LASTEXITCODE) { throw 'Fallo al compilar la prueba' }
.\build\confirmation.exe
```

## Solo aplicación

`bin/cell_scan.bin` contiene únicamente la aplicación. Respaldar la flash y verificar placa, arranque, firma, cifrado y tabla real antes de grabar. Se compiló para DIO de 4 MB y partición factory en 0x10000. Usar únicamente una partición de arranque compatible y de tamaño suficiente. Evitar el borrado completo, la sustitución de la tabla y del bootloader o escribir esta imagen al inicio de la flash.

`SHA256SUMS` verifica los archivos distribuidos. La fecha y el entorno de compilación pueden cambiar el hash al recompilar. Conservar las licencias incluidas y las de la revisión original.


## Alcance y trazabilidad de los resultados

El registro CRS indica MIB confirmado en 13 de 26 pruebas completas. El MIB es informacion publica de difusion LTE; por tanto, esos 13 resultados si cuentan como recepcion de informacion publica. No hubo evaluaciones CFI: 75 de 78 capturas se clasificaron como SF5, ninguna alcanzo coherencia minima de 0,80 y el maximo fue 0,606. La validacion CFI/PCFICH y cualquier afirmacion de registro en la red siguen pendientes. Las consultas de red documentadas registraron cero eventos.

El `app_main.c` y `cell_scan.bin` originales de CRS asociados a `ensayos_crs.json` (hash declarado `7B2F5489F7D7B5AC1D103620BB66C3BCAE2F7F30070FAF171A3FFD64F744E484`) fueron sobrescritos durante el empaquetado del diagnostico de reloj y no se recuperaron. No se debe atribuir ese hash al binario actualmente incluido ni afirmar que el binario CRS original puede reproducirse. Los archivos distribuidos `overlay/apps/cell_scan/main/app_main.c` y `bin/cell_scan.bin` son de la variante seleccionada y coinciden byte a byte con `variantes/seleccion/`; ese binario coincide con `firmware` en `ensayos_seleccion.json`. `overlay/components/lte_phy/dl_rar.c` se recupero de `D:\SkynetScratch\cfis3`.

