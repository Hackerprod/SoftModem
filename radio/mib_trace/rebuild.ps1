# Rebuild an isolated receive-only application from the pinned public scanner.
param([Parameter(Mandatory)][string]$Repo,[Parameter(Mandatory)][string]$Stage,
      [ValidateSet("trace","control","timing","combined","slope","chip","local","probe","sss","cross","track","center","residual","pbch","driftpb","halfpb","known","jointknown","factors","frontstats","dcprobe","dcbench")][string]$Variant="trace")
  
$ErrorActionPreference="Stop"
$rev="961c3ac1c07193c6ed492eb3cc1704ffa9005651"
if (Test-Path $Stage) { throw "Use a new staging directory" }
$root=(New-Item -ItemType Directory $Stage).FullName
git -C $Repo archive --format=zip --output="$root/source.zip" $rev apps/cell_scan apps/build_stamp.cmake components third_party LICENSE scripts/test_cell_regs.c
if ($LASTEXITCODE) { throw "Cannot export pinned source" }
Expand-Archive "$root/source.zip" "$root/src"
Copy-Item "$PSScriptRoot/../sib21/overlay/*" "$root/src" -Recurse -Force
$scan="$root/src/apps/cell_scan"
Copy-Item "$PSScriptRoot/../sib_compare/main/*" "$scan/main" -Force
Copy-Item "$PSScriptRoot/app_main.c","$PSScriptRoot/cp_meter.h" "$scan/main" -Force
# The midpoint experiment reuses the same decoder diagnostics.
$dcbench = $Variant -eq "dcbench"
$dcprobe = $Variant -in "dcprobe","dcbench"
if ($dcprobe) { $Variant = "driftpb" }
$front = $Variant -eq "frontstats"
if ($front) { $Variant = "driftpb" }
$half = $Variant -eq "halfpb"
if ($half) { $Variant = "driftpb" }
if ($Variant -eq "cross") { Copy-Item "$PSScriptRoot/sss_cross.c" "$scan/main/app_main.c" -Force } elseif ($Variant -eq "probe") { Copy-Item "$PSScriptRoot/chip_probe.c" "$scan/main/app_main.c" -Force } elseif ($Variant -eq "local") { Copy-Item "$PSScriptRoot/chip_local.c" "$scan/main/app_main.c" -Force } elseif ($Variant -ne "trace") {Copy-Item "$PSScriptRoot/${Variant}_main.c" "$scan/main/app_main.c" -Force}
if ($Variant -in "chip","local","probe","sss","cross","track","center","residual","pbch","driftpb") {Copy-Item "$PSScriptRoot/chip_clock.h" "$scan/main" -Force}
if ($Variant -eq "sss") {
    Copy-Item "$PSScriptRoot/sss_diag.h","$PSScriptRoot/sss_diag.inc" "$scan/main" -Force
    Add-Content "$scan/main/sss.c" -Value ([Environment]::NewLine+'#include "sss_diag.inc"') -Encoding ascii
}
if ($Variant -eq "cross") {
    Copy-Item "$PSScriptRoot/cross_diag.h","$PSScriptRoot/cross_diag.inc" "$scan/main" -Force
    Add-Content "$scan/main/sss.c" -Value ([Environment]::NewLine+'#include "cross_diag.inc"') -Encoding ascii
}
if ($Variant -in "track","center","residual","pbch","driftpb","jointknown","factors") {
    Copy-Item "$PSScriptRoot/track_diag.h","$PSScriptRoot/track_diag.inc" "$scan/main" -Force
    Add-Content "$scan/main/sss.c" -Value ([Environment]::NewLine+'#include "track_diag.inc"') -Encoding ascii
}
if ($Variant -in "pbch","driftpb") {
    # Instrument only the temporary receive decoder in this export.
    $phy="$root/src/components/lte_phy"
    Copy-Item "$PSScriptRoot/${Variant}_diag.h" "$scan/main" -Force
    Copy-Item "$PSScriptRoot/${Variant}_diag.h" $phy -Force
    python -B "$PSScriptRoot/instrument_${Variant}.py" "$phy/dl_rar.c"
    if ($LASTEXITCODE) { throw "PBCH diagnostic staging failed" }
}
if ($half) {
    python -B "$PSScriptRoot/make_halfpb.py" "$scan/main/app_main.c"
    if ($LASTEXITCODE) { throw "Midpoint source generation failed" }
}
# Generate deterministic software inputs with the host Python and NumPy.
if ($Variant -in "known","jointknown","factors") {
    if ($Variant -in "jointknown","factors") { python -B "$PSScriptRoot/gen_joint_known.py" "$scan/main" } else { python -B "$PSScriptRoot/gen_known.py" "$scan/main/known.inc" }
    if ($LASTEXITCODE) { throw "Fixture generation failed" }
    $phy="$root/src/components/lte_phy"
    Copy-Item "$PSScriptRoot/driftpb_diag.h" "$scan/main" -Force
    Copy-Item "$PSScriptRoot/driftpb_diag.h" $phy -Force
    python -B "$PSScriptRoot/instrument_driftpb.py" "$phy/dl_rar.c"
    if ($LASTEXITCODE) { throw "Decoder staging failed" }
}
if ($front) {
    python -B "$PSScriptRoot/make_frontstats.py" "$scan/main/app_main.c"
    if ($LASTEXITCODE) { throw "Front statistics generation failed" }
}
if ($dcprobe) {
    python -B "$PSScriptRoot/make_dcprobe.py" "$scan/main/app_main.c" "$phy/dl_rar.c"
    if ($LASTEXITCODE) { throw "DC probe staging failed" }
}
if ($dcbench) {
    # Use the same DC-aware decoder with a software-only entry point.
    python -B "$PSScriptRoot/gen_joint_known.py" "$scan/main"
    if ($LASTEXITCODE) { throw "DC fixture generation failed" }
    Copy-Item "$PSScriptRoot/dcbench_main.c" "$scan/main/app_main.c" -Force
}
Push-Location $scan
try {
    python "$env:IDF_PATH/tools/idf.py" build
    if ($LASTEXITCODE) { throw "Build failed" }
    Get-FileHash build/cell_scan.bin
} finally { Pop-Location }
