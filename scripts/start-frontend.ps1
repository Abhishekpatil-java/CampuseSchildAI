$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$vite = Join-Path $root 'frontend\node_modules\.bin\vite.cmd'
if (-not (Test-Path $vite)) { throw 'Frontend dependencies missing. Run scripts/setup.ps1 first.' }
$nodeHome = "$env:ProgramFiles\nodejs"
if (Test-Path (Join-Path $nodeHome 'node.exe')) { $env:PATH = "$nodeHome;$env:PATH" }
Push-Location (Join-Path $root 'frontend')
try { & $vite --host 127.0.0.1 --port 5173 --strictPort } finally { Pop-Location }
