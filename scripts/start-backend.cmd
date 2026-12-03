@echo off
setlocal
set "ROOT=%~dp0.."
for %%I in ("%ROOT%") do set "ROOT=%%~fI"
cd /d "%ROOT%"
set "PYTHONPATH=%ROOT%\backend"
set "PYTHON=%ROOT%\backend\.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
  echo Run scripts\setup.cmd first.
  exit /b 1
)
"%PYTHON%" -m alembic -c backend\alembic.ini upgrade head
if errorlevel 1 exit /b 1
"%PYTHON%" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
