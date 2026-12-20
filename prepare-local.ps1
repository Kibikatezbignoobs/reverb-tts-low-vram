param([Parameter(Mandatory=$true)][string]$Source)
$ErrorActionPreference = 'Stop'
$sourcePath = (Resolve-Path -LiteralPath $Source).Path
$dest = Join-Path $PSScriptRoot 'local'
$required = @('bin','bin-cuda','Reverb-TTS-Q8_0.gguf','mmproj-Reverb-TTS-F16.gguf')
foreach ($name in $required) {
    if (-not (Test-Path -LiteralPath (Join-Path $sourcePath $name))) { throw "Missing source: $name" }
}
New-Item -ItemType Directory -Path $dest -Force | Out-Null
foreach ($name in $required) {
    $target = Join-Path $dest $name
    if (Test-Path -LiteralPath $target) { Write-Host "Already exists, skipped: $target"; continue }
    Copy-Item -LiteralPath (Join-Path $sourcePath $name) -Destination $target -Recurse
}
New-Item -ItemType Directory -Path (Join-Path $PSScriptRoot 'private') -Force | Out-Null
Write-Host 'Local dependencies ready. Add an authorized reference WAV and matching transcript manually in private/.'
