# Receptor ESP32-S3 por UART0

El overlay adapta [NoModem](https://github.com/jonathanmuller/NoModem) a recepción de sincronización LTE pública. Solo devuelve agregados. Omite SoftSIM, MIB, SIB, NVS y el controlador de transmisión. La corrección se inicia en cero ppb. El control de enlace no_tx.cmake rechaza entradas esp_sdr_tx y esp_sdr_dac. El receptor llama a force_txon_mode(0,0,0) para desactivar TX.

## Compilar en PowerShell

Ejecutar desde esta carpeta con ESP-IDF 5.5.3 y Git. Cada ejecución usa una copia nueva. Elige diagnostico o base antes de compilar. La segunda variante usa el mismo overlay con el archivo base/app_main.c.

```powershell
$variante = 'diagnostico'
$paquete = (Get-Location).Path
$repo = (Resolve-Path '../../../NoModem').Path
$rev = 'c47d28d62d4e1b0a96826e987c8fd857d81acecb'
$tmp = New-Item -ItemType Directory (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
git -C $repo archive --format=zip --output="$tmp/src.zip" $rev apps components third_party LICENSE
if ($LASTEXITCODE) { throw 'No se pudo exportar la revision' }
Expand-Archive "$tmp/src.zip" "$tmp/src"
Copy-Item "$paquete/overlay/*" "$tmp/src" -Recurse -Force
Set-Location "$tmp/src/apps/cell_scan"
if ($variante -eq 'base') { Copy-Item "$paquete/base/app_main.c" main/app_main.c -Force }
$env:IDF_TOOLS_PATH = 'D:\ProgramFiles\Espressif\tools'
& 'D:\ProgramFiles\Espressif\esp-idf-v5.5.3\export.ps1'
python "$env:IDF_PATH/tools/idf.py" build
if ($LASTEXITCODE) { throw 'Fallo la compilacion' }
Get-FileHash build/cell_scan.bin
```

Los binarios en bin son solo la aplicación. SHA256SUMS verifica los archivos entregados. La fecha de compilación y el entorno local de ESP-IDF (v5.5.3-dirty) pueden cambiar el hash al recompilar. Conservar las licencias de licencias/ y las de la revisión original.

## Uso

Antes de grabar, respaldar la flash y comprobar placa, modo de arranque, cifrado, firma y tabla real. La compilación usa flash DIO de 4 MB y partición factory desde 0x10000. Solo escribir la aplicación en una partición de arranque compatible y de tamaño suficiente. Evitar el flasheo completo, borrar flash o sustituir la tabla y el bootloader. No usar los binarios como imágenes completas.

UART0 a 115200 baudios, comandos ASCII terminados en LF.

- `status` devuelve heap libre en bytes y corrección ppb.
- `selftest` procesa 30 señales sintéticas y 10 casos de ruido. La versión de diagnóstico informa progreso, tiempos y mínimo de pila libre. Esperar SELFTEST antes de enviar otro comando.
- `rx <kHz> <rondas>` acepta 1840000 a 2780000 kHz y 1 a 16 rondas de seis capturas. matches cuenta las ráfagas con la combinación fuerte PSS/SSS y disposición más frecuente, incluida la primera. cfo_hz es el promedio de frecuencia recibida menos oscilador local de ese grupo. Con cero coincidencias el valor cero carece de significado.
