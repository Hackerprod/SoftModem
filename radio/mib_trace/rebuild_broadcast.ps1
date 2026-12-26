# Build the drift receiver, add broadcast counters in staging, then rebuild.
param([Parameter(Mandatory)][string]$Repo,[Parameter(Mandatory)][string]$Stage,
      [ValidateSet("broadcast","broadcast_pair","broadcast_windows_sum","broadcast_contrast","broadcast_grid","broadcast_reverse")][string]$Variant="broadcast")

$ErrorActionPreference = "Stop"
$rootScript = Join-Path $PSScriptRoot "rebuild.ps1"
& $rootScript -Repo $Repo -Stage $Stage -Variant driftpb
if ($LASTEXITCODE) { throw "Base drift receiver staging failed" }

$root = (Resolve-Path -LiteralPath $Stage).Path
$scan = Join-Path $root "src/apps/cell_scan"
$phy = Join-Path $root "src/components/lte_phy/dl_rar.c"
$generator = @{ broadcast="make_broadcast.py"; broadcast_pair="make_paired_si.py"; broadcast_windows_sum="make_windows_si.py"; broadcast_contrast="make_contrast_si.py"; broadcast_grid="make_grid_si.py"; broadcast_reverse="make_reverse_si.py" }
python -B (Join-Path $PSScriptRoot $generator[$Variant]) `
    (Join-Path $scan "main/app_main.c") $phy
if ($LASTEXITCODE) { throw "Broadcast instrumentation staging failed" }

Push-Location $scan
try {
    python "$env:IDF_PATH/tools/idf.py" build
    if ($LASTEXITCODE) { throw "Broadcast build failed" }
    Get-FileHash "build/cell_scan.bin"
} finally { Pop-Location }
