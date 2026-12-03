$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Backend environment missing. Run scripts/setup.ps1 first.' }
Push-Location $root
try {
	& $python -m alembic -c backend/alembic.ini upgrade head
	if ($LASTEXITCODE -ne 0) { throw 'Database migration failed.' }
	& $python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
} finally { Pop-Location }
