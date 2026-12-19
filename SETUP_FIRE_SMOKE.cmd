@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run SETUP_WINDOWS.cmd first.
 exit /b 1
)
.venv\Scripts\python.exe -c "import onnxruntime"
if errorlevel 1 (
 .venv\Scripts\python.exe -m pip install "onnxruntime>=1.20,<2"
 if errorlevel 1 exit /b 1
)
.venv\Scripts\python.exe download_fire_smoke.py
exit /b %errorlevel%
