@echo off
setlocal
cd /d "%~dp0"
if not exist "%~dp0.venv\Scripts\python.exe" (
 echo [ERROR] Missing .venv. Please run setup_windows.cmd first.
 pause
 exit /b 1
)
"%~dp0.venv\Scripts\python.exe" -m streamlit run "%~dp0app.py" --server.address 127.0.0.1
if errorlevel 1 (
 echo [ERROR] Streamlit failed. Please read the error above.
 pause
 exit /b 1
)
