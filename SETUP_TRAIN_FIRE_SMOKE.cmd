@echo off
setlocal
cd /d "%~dp0"
if not exist ".train-venv\Scripts\python.exe" (
 py -3.11 -m venv .train-venv
 if errorlevel 1 goto fail
)
echo Installing training dependencies in separate .train-venv. Existing dashboard environment is unchanged.
.train-venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto fail
.train-venv\Scripts\python.exe -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 goto fail
.train-venv\Scripts\python.exe -m pip install "ultralytics>=8.4,<9" "onnx>=1.16,<2" "onnxruntime>=1.20,<2" kagglehub pyyaml
if errorlevel 1 goto fail
.train-venv\Scripts\python.exe -c "import torch; print('PyTorch:',torch.__version__,'CUDA:',torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'GPU not available'); assert torch.cuda.is_available(), 'NVIDIA GPU not detected; update NVIDIA driver or choose CPU explicitly'"
if errorlevel 1 goto fail
echo Training environment ready.
exit /b 0
:fail
echo Setup failed. Keep this output; do not reinstall the dashboard environment.
pause
exit /b 1
