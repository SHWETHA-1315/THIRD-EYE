@echo off
setlocal
cd /d "%~dp0"
echo Close the running dashboard before continuing.
echo This installs the CUDA PyTorch build and requires internet and several GB of disk space.
if not exist .venv\Scripts\python.exe (echo First run SETUP_WINDOWS.cmd & pause & exit /b 1)
.venv\Scripts\python.exe -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 (echo GPU setup failed. Share the error above. & pause & exit /b 1)
.venv\Scripts\python.exe -c "import torch;print('PyTorch:',torch.__version__);print('GPU available:',torch.cuda.is_available());print('GPU:',torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'Not available')"
pause
