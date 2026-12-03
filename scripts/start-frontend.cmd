@echo off
setlocal
set "ROOT=%~dp0.."
for %%I in ("%ROOT%") do set "ROOT=%%~fI"
if not exist "%ROOT%\frontend\node_modules\.bin\vite.cmd" (
  echo Run scripts\setup.cmd first.
  exit /b 1
)
set "PATH=%ProgramFiles%\nodejs;%PATH%"
call "%ProgramFiles%\nodejs\npm.cmd" --prefix "%ROOT%\frontend" run dev -- --host 127.0.0.1 --port 5173 --strictPort
