@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
for %%V in (3.12 3.11 3.13 3.14) do (
 py -%%V -c "import struct; assert struct.calcsize('P')==8" >nul 2>nul
 if not errorlevel 1 (
  py -%%V -m venv .venv
  if errorlevel 1 goto fail
  goto install
 )
)
python -c "import sys,struct;sys.exit(0 if (3,11)<=sys.version_info[:2]<=(3,14) and struct.calcsize('P')==8 else 1)"
if errorlevel 1 (
 echo Install 64-bit Python 3.12: winget install --id Python.Python.3.12 --exact --scope user
 goto fail
)
python -m venv .venv
if errorlevel 1 goto fail
:install
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install cv2-enumerate-cameras==1.3.3
if errorlevel 1 echo Optional camera-name detection unavailable.
.venv\Scripts\python.exe setup_all_models.py
if errorlevel 1 goto fail
echo Setup complete.
exit /b 0
:fail
echo Setup failed. Keep this window open and share the error.
pause
exit /b 1
