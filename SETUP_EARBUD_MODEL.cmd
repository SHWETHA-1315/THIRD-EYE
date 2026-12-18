@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo First run SETUP_WINDOWS.cmd and complete setup.
 pause
 exit /b 1
)
.venv\Scripts\python.exe -m pip install ultralytics
if errorlevel 1 (
 echo Setup failed. Please share the error above.
 pause
 exit /b 1
)
echo Earbud detector dependencies installed. Restart dashboard.
pause
