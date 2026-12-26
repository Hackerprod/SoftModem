# Rebuild an isolated receive-only application from the pinned public scanner.
param([Parameter(Mandatory)][string]$Repo,[Parameter(Mandatory)][string]$Stage,
      [ValidateSet("paired","age","dual","extended")][string]$Variant="paired")
  
$ErrorActionPreference="Stop"
$rev="961c3ac1c07193c6ed492eb3cc1704ffa9005651"
if (Test-Path $Stage) { throw "Use a new staging directory" }
$root=(New-Item -ItemType Directory $Stage).FullName
git -C $Repo archive --format=zip --output="$root/source.zip" $rev apps/cell_scan apps/build_stamp.cmake components third_party LICENSE scripts/test_cell_regs.c
if ($LASTEXITCODE) { throw "Cannot export pinned source" }
Expand-Archive "$root/source.zip" "$root/src"
Copy-Item "$PSScriptRoot/../sib21/overlay/*" "$root/src" -Recurse -Force
$scan="$root/src/apps/cell_scan"
Copy-Item "$PSScriptRoot/main/*" "$scan/main" -Force
if ($Variant -ne "paired") {Copy-Item "$PSScriptRoot/${Variant}_main.c" "$scan/main/app_main.c" -Force}
Push-Location $scan
try {
    python "$env:IDF_PATH/tools/idf.py" build
    if ($LASTEXITCODE) { throw "Build failed" }
    Get-FileHash build/cell_scan.bin
} finally { Pop-Location }

