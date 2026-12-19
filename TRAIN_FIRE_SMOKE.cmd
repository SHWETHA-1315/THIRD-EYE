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
.train-venv\Scripts\python.exe train_fire_smoke.py %*
if errorlevel 1 (
 echo Training failed. Share the error above.
 pause
 exit /b 1
)
echo Training complete. See training_runs for best.pt and test metrics.
pause
