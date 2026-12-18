@echo off
setlocal
cd /d "%~dp0"
python --version
if errorlevel 1 goto fail
python -c "import sys,struct;sys.exit(0 if (3,11)<=sys.version_info[:2]<=(3,14) and struct.calcsize('P')==8 else 1)"
if errorlevel 1 (echo Need 64-bit Python 3.11 to 3.14.& goto fail)
if not exist .venv\Scripts\python.exe python -m venv .venv
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install cv2-enumerate-cameras==1.3.3
if errorlevel 1 echo Optional camera-name detection unavailable. Manual camera indices still work.
echo Dependencies installed. Models are bundled. Run RUN_WEBSITE.cmd.
pause
exit /b 0
:fail
echo Setup failed. Keep this window open and share the error.
pause
exit /b 1
