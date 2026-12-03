$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $python) {
    $candidate = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
    if (Test-Path $candidate) { $python = $candidate }
}
if (-not $python) { throw 'Python 3.11+ is required. Install it from python.org or Windows Package Manager.' }
$node = (Get-Command node.exe -ErrorAction SilentlyContinue).Source
if (-not $node -and (Test-Path "$env:ProgramFiles\nodejs\node.exe")) { $node = "$env:ProgramFiles\nodejs\node.exe" }
if (-not $node) { throw 'Node.js LTS is required. Install it from nodejs.org or Windows Package Manager.' }
$npm = Join-Path (Split-Path -Parent $node) 'npm.cmd'
if (-not (Test-Path $npm)) { throw "npm was not found beside $node" }
$env:PATH = "$(Split-Path -Parent $node);$env:PATH"
$venv = Join-Path $root 'backend\.venv'
if (-not (Test-Path $venv)) { & $python -m venv $venv }
& (Join-Path $venv 'Scripts\python.exe') -m pip install --upgrade pip
& (Join-Path $venv 'Scripts\python.exe') -m pip install -r (Join-Path $root 'backend\requirements.txt')
Push-Location (Join-Path $root 'frontend')
try { & $npm install } finally { Pop-Location }
Write-Host 'Setup complete. Copy .env.example to .env, set a private JWT_SECRET, then run scripts/start-backend.ps1 and scripts/start-frontend.ps1.'
