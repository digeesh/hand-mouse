@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto setup
".venv\Scripts\python.exe" -c "import cv2, mediapipe, PIL, tkinter" >nul 2>&1
if errorlevel 1 goto setup
goto launch

:setup
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1"
if errorlevel 1 (
    echo Setup failed. See the message above.
    pause
    exit /b 1
)

:launch
".venv\Scripts\python.exe" app.py
if errorlevel 1 (
    echo HandMouse exited with an error.
    echo To reinstall dependencies, run setup.ps1 using PowerShell.
    pause
)
