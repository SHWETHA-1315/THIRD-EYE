@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run SETUP_WINDOWS.cmd first.
 exit /b 1
)
.venv\Scripts\python.exe collect_seatbelt.py %*
