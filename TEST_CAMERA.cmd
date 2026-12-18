@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run SETUP_WINDOWS.cmd first.
 pause
 exit /b 1
)
set "CAM=0"
set /p "CAM=Enter camera index [default 0]: "
.venv\Scripts\python.exe camera_test.py --camera "%CAM%"
pause
