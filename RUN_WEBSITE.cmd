@echo off
setlocal
cd /d "%~dp0"
title THIRD EYE - Driver Monitoring
echo THIRD EYE - Close any old dashboard console before proceeding.
if not exist ".venv\Scripts\python.exe" goto setup
.venv\Scripts\python.exe -c "import mediapipe, cv2, ultralytics, torch, onnxruntime, serial, numpy, psutil"
if errorlevel 1 goto setup
goto models
:setup
call SETUP_WINDOWS.cmd
if errorlevel 1 exit /b 1
goto launch
:models
.venv\Scripts\python.exe setup_all_models.py
if errorlevel 1 goto fail
:launch
echo Opening a new local dashboard address...
.venv\Scripts\python.exe web_app.py --port 0
if errorlevel 1 goto fail
exit /b 0
:fail
echo Dashboard setup or startup failed. Share the error above.
pause
exit /b 1
