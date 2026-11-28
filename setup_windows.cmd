@echo off
setlocal
cd /d "%~dp0"
echo ========================================
echo EchoPatrol Windows setup
 echo ========================================
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo [ERROR] FFmpeg not found. Install FFmpeg and put its bin directory on PATH.
  echo Download: https://ffmpeg.org/download.html
  pause
  exit /b 1
)
py -3.12 --version >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python 3.12 not found. Install 64-bit Python 3.12 first.
  echo Download: https://www.python.org/downloads/
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0create_desktop_shortcut.ps1"
if errorlevel 1 goto fail
echo.
echo [OK] Installation complete. Use the Desktop EchoPatrol shortcut.
echo Starting website now...
call "%~dp0start_website.bat"
exit /b %errorlevel%
:fail
echo.
echo [ERROR] Installation failed. Read the error details above.
pause
exit /b 1
