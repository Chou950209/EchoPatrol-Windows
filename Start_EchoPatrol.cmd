@echo off
setlocal
cd /d "%~dp0"
set "PYLIVE=%~dp0.live-env\Scripts\python.exe"
if exist "%PYLIVE%" goto deps
py -3.12-64 -c "import tkinter" >nul 2>nul
if errorlevel 1 (
 echo Please install Python 3.12 x64 with the Python Launcher and Tcl/Tk, then open this file again.
 echo https://www.python.org/downloads/windows/
 pause
 exit /b 1
)
py -3.12-64 -m venv ".live-env"
if errorlevel 1 goto failed
:deps
if exist ".live-env\desktop-ready-v1" goto start
"%PYLIVE%" -m pip install -r desktop-requirements.txt
if errorlevel 1 goto failed
"%PYLIVE%" -c "import tkinter, numpy, scipy, onnxruntime, huggingface_hub, webrtcvad, pyaudiowpatch"
if errorlevel 1 goto failed
type nul > ".live-env\desktop-ready-v1"
:start
"%PYLIVE%" "%~dp0desktop_live.py"
if errorlevel 1 goto failed
exit /b 0
:failed
echo EchoPatrol did not finish successfully. See details above, then retry.
pause
exit /b 1
