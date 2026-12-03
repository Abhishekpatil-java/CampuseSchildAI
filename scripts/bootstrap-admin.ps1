$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Backend environment missing. Run scripts/setup.ps1 first.' }
if (-not (Test-Path (Join-Path $root '.env'))) { throw 'Create the workspace .env file from .env.example and set the BOOTSTRAP_ADMIN_* values first.' }
$previousPythonPath = $env:PYTHONPATH
Push-Location $root
$env:PYTHONPATH = Join-Path $root 'backend'
try {
  & $python -m alembic -c backend/alembic.ini upgrade head
  if ($LASTEXITCODE -ne 0) { throw 'Database migration failed.' }
  & $python -m app.bootstrap_admin
} finally {
  Pop-Location
  if ($null -eq $previousPythonPath) {
    Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
  } else {
    $env:PYTHONPATH = $previousPythonPath
  }
}
