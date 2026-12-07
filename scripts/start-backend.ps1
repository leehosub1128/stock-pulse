$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$bundledPython = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
Set-Location $projectRoot
$projectPython = Join-Path $projectRoot 'backend\.venv\Scripts\python.exe'
if (Test-Path -LiteralPath $projectPython) {
    & $projectPython 'backend\server.py'
} elseif (Test-Path -LiteralPath $bundledPython) {
    & $bundledPython 'backend\server.py'
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    py -3 'backend\server.py'
} else {
    python 'backend\server.py'
}
