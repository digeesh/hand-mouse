@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1"
if errorlevel 1 (
    echo Setup failed. See the message above.
    pause
    exit /b 1
)
echo Setup complete. Double-click Run.cmd to start.
pause
