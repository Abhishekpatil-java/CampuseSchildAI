@echo off
setlocal
set "ROOT=%~dp0.."
for %%I in ("%ROOT%") do set "ROOT=%%~fI"
set "PYTHONPATH=%ROOT%\backend"
"%ROOT%\backend\.venv\Scripts\python.exe" -m pytest -q "%ROOT%\backend\tests"
