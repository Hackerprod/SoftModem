# MIB público en ESP32-S3

El receptor usa UART0 a 115200 baudios. Recibe únicamente sincronización LTE y PBCH de FDD con prefijo normal. No usa SIM, SIB, NVS ni transmisión de radio. El comando ASCII termina en LF.

`mib <kHz> <rondas>` admite 1840000 a 2780000 kHz y de 1 a 16 rondas de seis capturas. Esperar `READY` al inicio y una línea `MIB` o `ERR` antes de otra orden.

- `pss` y `sss` cuentan capturas fuertes. `matches` indica la frecuencia de aparición del grupo elegido. `cfo_hz` promedia su desfase y solo tiene sentido si hay coincidencias.
- `real_cell` resume la comprobación PSS a 40 MS/s. `pass` indica al menos una coincidencia, `miss` ninguna entre las sondas válidas, `error` ninguna sonda válida y `skip` ausencia de candidato. Es independiente del PBCH. Un MIB confirmado sin esta coincidencia puede proceder de una imagen espectral.
- `attempts` cuenta decodificaciones a 16 MS/s en hasta seis oportunidades de subtrama cero. `precise` cuenta los ajustes CRS aceptados. La corrección del oscilador es temporal. Si falla el ajuste CRS se descarta su estimación y se usa el residual de la corrección PSS.
- `crc` cuenta aciertos y `valid` los que tienen campos permitidos. `confirmed=1` exige dos capturas distintas en la misma sintonía y sincronización, con ancho, puertos y PHICH iguales y avance temporal de SFN cada 10 ms módulo 1024. Solo entonces se informan `nprb` y `ports` distintos de cero.
- `errors`, `last_error`, `elapsed_ms` y `stack` indican incidencias, último código, duración y mínimo de pila libre en bytes. No se imprimen identificadores, SFN ni muestras.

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

El enlace ejecuta `no_tx.cmake`. Con `xtensa-esp-elf-nm build/cell_scan.elf` se puede verificar la presencia de `esp_sdr_mib_decode` y la ausencia de entradas `esp_sdr_tx_`, `esp_sdr_dac_` y `esp_sdr_si_`. El controlador RX llama a `force_txon_mode(0,0,0)` para apagar TX. Los símbolos `pusch_arena_*` gestionan memoria temporal compartida del decodificador.

Prueba opcional de coherencia desde la misma carpeta de compilación en una consola de desarrollador de Visual Studio con MSVC.

```powershell
cl /std:c11 /I main /I build\config /I ..\..\components\lte_phy\include /Fo:build\confirmation.obj /Fe:build\confirmation.exe tests\confirmation_test.c
if ($LASTEXITCODE) { throw 'Fallo al compilar la prueba' }
.\build\confirmation.exe
```

## Solo aplicación

`bin/cell_scan.bin` contiene únicamente la aplicación. Respaldar la flash y verificar placa, arranque, firma, cifrado y tabla real antes de grabar. Se compiló para DIO de 4 MB y partición factory en 0x10000. Usar únicamente una partición de arranque compatible y de tamaño suficiente. Evitar el borrado completo, la sustitución de la tabla y del bootloader o escribir esta imagen al inicio de la flash.

`SHA256SUMS` verifica los archivos distribuidos. La fecha y el entorno de compilación pueden cambiar el hash al recompilar. Conservar las licencias incluidas y las de la revisión original.
