@echo off
setlocal
cd /d "%~dp0"
if not exist ".train-venv\Scripts\python.exe" goto setup
if not exist ".train-venv\TRAIN_READY" goto setup
goto train
:setup
call SETUP_TRAIN_FIRE_SMOKE.cmd
if errorlevel 1 exit /b 1
:train
.train-venv\Scripts\python.exe train_seatbelt.py %*
if errorlevel 1 (
 echo Training or validation failed. Review output above.
 pause
 exit /b 1
)
pause
