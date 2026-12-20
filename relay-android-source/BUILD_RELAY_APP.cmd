@echo off
setlocal
cd /d "%~dp0"
if not exist "%~dp0gradlew.bat" (
 echo ERROR: gradlew.bat is missing. Extract ALL files from the ZIP first.
 pause
 exit /b 1
)
if not exist "%~dp0gradle\wrapper\gradle-wrapper.jar" (
 echo ERROR: Gradle wrapper JAR missing. Extract the entire ZIP.
 pause
 exit /b 1
)
if not defined ANDROID_HOME if exist "%LOCALAPPDATA%\Android\Sdk" set "ANDROID_HOME=%LOCALAPPDATA%\Android\Sdk"
if not defined JAVA_HOME if exist "C:\Program Files\Android\Android Studio\jbr\bin\java.exe" set "JAVA_HOME=C:\Program Files\Android\Android Studio\jbr"
echo Building R21 Relay. Internet may be required for Gradle and dependencies.
call "%~dp0gradlew.bat" --no-daemon :app:assembleDebug --stacktrace > "%~dp0BUILD_RELAY_LOG.txt" 2>&1
if errorlevel 1 (
 type "%~dp0BUILD_RELAY_LOG.txt"
 echo Build failed. Share BUILD_RELAY_LOG.txt.
 pause
 exit /b 1
)
copy /Y "%~dp0app\build\outputs\apk\debug\app-debug.apk" "%~dp0THIRD-EYE-Relay.apk" >nul
if errorlevel 1 (
 echo APK copy failed. Check app\build\outputs\apk\debug.
 pause
 exit /b 1
)
echo APK: %~dp0THIRD-EYE-Relay.apk
explorer.exe /select,"%~dp0THIRD-EYE-Relay.apk"
pause
