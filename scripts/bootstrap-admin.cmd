@echo off
setlocal
set "ROOT=%~dp0.."
for %%I in ("%ROOT%") do set "ROOT=%%~fI"
cd /d "%ROOT%"
set "PYTHONPATH=%ROOT%\backend"
set "PYTHON=%ROOT%\backend\.venv\Scripts\python.exe"
"%PYTHON%" -m alembic -c backend\alembic.ini upgrade head
if errorlevel 1 exit /b 1
"%PYTHON%" -m app.bootstrap_admin
