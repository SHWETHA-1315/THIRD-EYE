@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
 echo Set up the project with SETUP_WINDOWS.cmd first.
 pause
 exit /b 1
)
.venv\Scripts\python.exe benchmark_r7.py --stress
pause
