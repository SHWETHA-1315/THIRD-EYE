@echo off
setlocal
cd /d "%~dp0"
set THIRD_EYE_TRT=1
set THIRD_EYE_FP16=1
call RUN_WEBSITE.cmd
