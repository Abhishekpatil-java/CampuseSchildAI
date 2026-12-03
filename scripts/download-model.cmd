@echo off
setlocal
set "ROOT=%~dp0.."
for %%I in ("%ROOT%") do set "ROOT=%%~fI"
"%ROOT%\backend\.venv\Scripts\python.exe" "%ROOT%\scripts\download-model.py"
if errorlevel 1 exit /b 1
"%ROOT%\backend\.venv\Scripts\python.exe" "%ROOT%\scripts\download-specialized-models.py"
