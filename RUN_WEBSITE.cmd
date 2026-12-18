@echo off
setlocal
cd /d "%~dp0"
title THIRD EYE - T3-02 DRIVER MONITOR
echo THIRD EYE - T3-02 DRIVER MONITORING DASHBOARD
echo Stop the old camera app and close the old dashboard console first.
echo A NEW local address will open automatically. Do not use the old browser tab.
if not exist ".venv\Scripts\python.exe" (
 call SETUP_WINDOWS.cmd
 if errorlevel 1 exit /b 1
)
.venv\Scripts\python.exe web_app.py --port 0
if errorlevel 1 (
 echo Dashboard could not start. Read the error above.
 pause
)
