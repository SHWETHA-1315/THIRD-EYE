@echo off
setlocal
cd /d "%~dp0"
call "%~dp0relay-android-source\BUILD_RELAY_APP.cmd"
exit /b %errorlevel%
