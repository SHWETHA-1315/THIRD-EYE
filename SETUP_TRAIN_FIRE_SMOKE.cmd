@echo off
setlocal
cd /d "%~dp0"
if exist ".train-venv\Scripts\python.exe" goto install
rem Do not require the optional Windows py launcher.
rem Prefer an explicit installation, then standard Python installation folders.
if defined THIRDEYE_TRAIN_PYTHON (
 call :try_python "%THIRDEYE_TRAIN_PYTHON%"
 if not errorlevel 1 goto install
)
for %%V in (311 312 313) do (
 call :try_python "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
 if not errorlevel 1 goto install
 call :try_python "%ProgramFiles%\Python%%V\python.exe"
 if not errorlevel 1 goto install
 call :try_python "C:\Python%%V\python.exe"
 if not errorlevel 1 goto install
)
where py >nul 2>&1
if not errorlevel 1 (
 for %%V in (3.11 3.12 3.13) do (
  py -%%V -c "import struct; assert struct.calcsize('P')==8" >nul 2>&1
  if not errorlevel 1 (
   py -%%V -m venv .train-venv
   if not errorlevel 1 goto install
  )
 )
)
for /f "delims=" %%P in ('where python 2^>nul') do (
 call :try_python "%%P"
 if not errorlevel 1 goto install
)
echo No compatible 64-bit Python 3.11, 3.12 or 3.13 found.
echo In PowerShell, run this command to install Python 3.11:
echo winget install --id Python.Python.3.11 --exact --scope user
echo After installation, rerun TRAIN_FIRE_SMOKE.cmd.
echo Existing Python 3.14 and dashboard environment can remain installed.
goto fail

:install
.train-venv\Scripts\python.exe -c "import sys,struct; print('Training Python:',sys.executable,sys.version.split()[0]); assert (3,11)<=sys.version_info[:2]<=(3,13) and struct.calcsize('P')==8"
if errorlevel 1 (
 echo The existing .train-venv uses an incompatible Python. Rename only .train-venv and rerun setup.
 goto fail
)
if exist ".train-venv\TRAIN_READY" del ".train-venv\TRAIN_READY"
echo Installing training dependencies in separate .train-venv. Existing dashboard environment is unchanged.
.train-venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto fail
.train-venv\Scripts\python.exe -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 goto fail
.train-venv\Scripts\python.exe -m pip install "ultralytics>=8.4,<9" "onnx>=1.16,<2" "onnxruntime>=1.20,<2" kagglehub pyyaml
if errorlevel 1 goto fail
.train-venv\Scripts\python.exe -c "import torch,ultralytics,onnx,onnxruntime,kagglehub,yaml; print('PyTorch:',torch.__version__,'CUDA:',torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'GPU not available'); assert torch.cuda.is_available(), 'NVIDIA GPU not detected; check NVIDIA driver'"
if errorlevel 1 goto fail
echo ready>".train-venv\TRAIN_READY"
echo Training environment ready.
exit /b 0

:try_python
if "%~1"=="" exit /b 1
if not exist "%~1" exit /b 1
"%~1" -c "import sys,struct;assert (3,11)<=sys.version_info[:2]<=(3,13) and struct.calcsize('P')==8" >nul 2>&1
if errorlevel 1 exit /b 1
echo Found compatible Python: %~1
"%~1" -m venv .train-venv
exit /b %errorlevel%

:fail
echo Setup failed. Keep this output; do not reinstall the dashboard environment.
pause
exit /b 1
