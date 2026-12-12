@echo off
setlocal
cd /d "%~dp0"
if not exist "Runtime\pythonw.exe" (
  echo Extract the full ZIP to a local folder first.
  pause
  exit /b 1
)
start "" "%~dp0Runtime\pythonw.exe" -B "%~dp0launch.py"
