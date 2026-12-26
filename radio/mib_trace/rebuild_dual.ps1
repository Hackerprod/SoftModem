# Reproduce the public SIB1 transport measurements in a fresh staging tree.
param([Parameter(Mandatory)][string]$Repo,[Parameter(Mandatory)][string]$Stage)
$ErrorActionPreference = "Stop"
& "$PSScriptRoot/rebuild_full.ps1" -Repo $Repo -Stage $Stage -Variant full_hyper
if ($LASTEXITCODE) { throw "Base receiver build failed" }
$root = (Resolve-Path -LiteralPath $Stage).Path
$scan = Join-Path $root "src/apps/cell_scan"
if (!(Select-String -Quiet -Path "$scan/sdkconfig" -Pattern '^CONFIG_CELL_SCAN_RX_ONLY=y$')) {
    throw "Expected RX-only staging build"
}
python -B "$PSScriptRoot/make_gap.py" "$scan/main/app_main.c" "$root/src/components/lte_phy/dl_rar.c"
if ($LASTEXITCODE) { throw "Counter generation failed" }
python -B "$PSScriptRoot/make_gap8.py" "$scan/main/app_main.c" "$root/src/components/lte_phy/dl_rar.c"
if ($LASTEXITCODE) { throw "Extended measurement staging failed" }
# Timing comparisons always keep all eight attempts and the shared mask path.
python -B "$PSScriptRoot/make_cost.py" "$scan/main/app_main.c" "$root/src/components/lte_phy/dl_rar.c"
if ($LASTEXITCODE) { throw "Timing staging failed" }
python -B "$PSScriptRoot/make_batch.py" "$scan/main/app_main.c" "$root/src/components/lte_phy/dl_rar.c" only
if ($LASTEXITCODE) { throw "Mask staging failed" }
python -B "$PSScriptRoot/make_sched.py" "$scan/main/app_main.c" "$root/src/components/lte_phy/dl_rar.c"
if ($LASTEXITCODE) { throw "Schedule stage failed" }
python -B "$PSScriptRoot/make_dual.py" "$scan/main/app_main.c" "$root/src/components/lte_phy/dl_rar.c"
if ($LASTEXITCODE) { throw "Dual stage failed" }
Push-Location $scan
try {
    python "$env:IDF_PATH/tools/idf.py" build
    if ($LASTEXITCODE) { throw "Receiver build failed" }
    Get-FileHash build/cell_scan.bin
} finally { Pop-Location }
