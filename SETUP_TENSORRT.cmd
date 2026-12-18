@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe call SETUP_WINDOWS.cmd
if not exist .venv\Scripts\python.exe goto fail
.venv\Scripts\python.exe -c "import torch; assert torch.cuda.is_available(), 'CUDA unavailable'"
if errorlevel 1 (echo Run SETUP_GPU_OPTIONAL.cmd first. & goto fail)
.venv\Scripts\python.exe -m pip install "tensorrt-cu12>=10.13,<11" "onnx>=1.17" onnxslim
if errorlevel 1 goto fail
.venv\Scripts\python.exe build_tensorrt.py
if errorlevel 1 goto fail
echo TensorRT setup completed. Run RUN_R8_TENSORRT.cmd.
pause
exit /b 0
:fail
echo TensorRT setup failed. Original PyTorch mode remains available. Share this console output.
pause
exit /b 1
