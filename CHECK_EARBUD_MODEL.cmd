@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run SETUP_WINDOWS.cmd first.
 pause
 exit /b 1
)
.venv\Scripts\python.exe check_earbud_model.py %*
if errorlevel 1 echo Model check failed. Send the exact output above.
pause
