# Build the drift receiver, add broadcast counters in staging, then rebuild.
param([Parameter(Mandatory)][string]$Repo,[Parameter(Mandatory)][string]$Stage,
    [ValidateSet("full_order","full_mask","full_hyper")][string]$Variant="full_hyper")
$ErrorActionPreference = "Stop"
$rootScript = Join-Path $PSScriptRoot "rebuild.ps1"
& $rootScript -Repo $Repo -Stage $Stage -Variant driftpb
if ($LASTEXITCODE) { throw "Base drift receiver staging failed" }

$root = (Resolve-Path -LiteralPath $Stage).Path
$scan = Join-Path $root "src/apps/cell_scan"
$phy = Join-Path $root "src/components/lte_phy/dl_rar.c"
$generator = @{ full_order="make_full_si.py"; full_mask="make_mask_si.py"; full_hyper="make_hyper_si.py" }
python -B (Join-Path $PSScriptRoot $generator[$Variant]) `
    (Join-Path $scan "main/app_main.c") $phy
if ($LASTEXITCODE) { throw "Broadcast instrumentation staging failed" }

Push-Location $scan
try {
    python "$env:IDF_PATH/tools/idf.py" build
    if ($LASTEXITCODE) { throw "Broadcast build failed" }
    Get-FileHash "build/cell_scan.bin"
} finally { Pop-Location }
