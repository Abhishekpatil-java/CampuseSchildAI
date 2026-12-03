@echo off
setlocal
set "ROOT=%~dp0.."
for %%I in ("%ROOT%") do set "ROOT=%%~fI"
set "PYTHON=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PYTHON%" set "PYTHON="
if not defined PYTHON (
  for /f "delims=" %%P in ('where python 2^>nul') do if not defined PYTHON set "PYTHON=%%P"
)
if not defined PYTHON (
  echo Python 3.11+ was not found. Install Python and retry.
  exit /b 1
)
if not exist "%ProgramFiles%\nodejs\node.exe" (
  echo Node.js LTS was not found. Install Node.js and retry.
  exit /b 1
)
set "PATH=%ProgramFiles%\nodejs;%PATH%"
if not exist "%ROOT%\backend\.venv\Scripts\python.exe" "%PYTHON%" -m venv "%ROOT%\backend\.venv"
if errorlevel 1 exit /b 1
"%ROOT%\backend\.venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 exit /b 1
"%ROOT%\backend\.venv\Scripts\python.exe" -m pip install -r "%ROOT%\backend\requirements.txt"
if errorlevel 1 exit /b 1
call "%ProgramFiles%\nodejs\npm.cmd" --prefix "%ROOT%\frontend" install
if errorlevel 1 exit /b 1
echo Setup complete. Copy .env.example to .env and set a private JWT_SECRET.
