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
rem Repair the original clone's missing core models before opening the dashboard.
if not exist "models\face_landmarker.task" goto coremodels
if not exist "models\hand_landmarker.task" goto coremodels
if not exist "models\pose_landmarker_lite.task" goto coremodels
if not exist "models\efficientdet_lite0.tflite" goto coremodels
goto driver_model
:coremodels
.venv\Scripts\python.exe setup_model.py
if errorlevel 1 (
 echo Required camera models could not be downloaded. Check internet or copy models from the R17 ZIP.
 pause
 exit /b 1
)
:driver_model
rem One-time repair for cloned repositories which exclude model binaries.
.venv\Scripts\python.exe -c "from behaviour_model import verified,MODEL_PATH; import sys; sys.exit(0 if verified(MODEL_PATH) else 1)"
if errorlevel 1 (
 echo Seat belt model missing or invalid. Downloading verified pretrained weights now...
 .venv\Scripts\python.exe download_driver_model.py
 if errorlevel 1 echo WARNING: Seat belt model unavailable. Copy models\driver_behaviour.pt from the model pack or retry DOWNLOAD_DRIVER_MODEL.cmd.
)
:firemodel
rem First-time optional fire/smoke setup. No network use by camera inference.
if not exist "models\fire-smoke-yolov8n.onnx" (
 call SETUP_FIRE_SMOKE.cmd
 if errorlevel 1 echo Fire/smoke AI not installed; limited visual fallback only.
) else (
 .venv\Scripts\python.exe -c "import onnxruntime"
 if errorlevel 1 (
  call SETUP_FIRE_SMOKE.cmd
  if errorlevel 1 echo Fire/smoke AI not installed; limited visual fallback only.
 )
)
.venv\Scripts\python.exe web_app.py --port 0
if errorlevel 1 (
 echo Dashboard could not start. Read the error above.
 pause
)
