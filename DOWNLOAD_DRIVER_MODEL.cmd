@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run SETUP_WINDOWS.cmd first.
 pause
 exit /b 1
)
.venv\Scripts\python.exe download_driver_model.py
if errorlevel 1 (
 echo Download or model validation failed. Check internet and error above.
 pause
 exit /b 1
)
echo Model ready. Restart RUN_WEBSITE.cmd for offline detection.
pause
