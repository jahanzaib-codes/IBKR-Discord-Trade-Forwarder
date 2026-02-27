@echo off
echo ============================================
echo   IBKR to Discord Trade Forwarder
echo ============================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.9+ from https://www.python.org
    pause
    exit /b 1
)

:: Install requirements
echo [1/2] Installing dependencies...
pip install -r requirements.txt --quiet

echo [2/2] Launching dashboard...
echo.
python main.py

pause
