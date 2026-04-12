@echo off
echo ================================================
echo  Price Monitor - Setup
echo ================================================
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Please install Python 3.9+ from https://python.org
    pause
    exit /b 1
)

python --version
echo.
echo Installing dependencies...
pip install -r requirements.txt

if errorlevel 1 (
    echo.
    echo ERROR: Installation failed. Try running as Administrator.
    pause
    exit /b 1
)

echo.
echo ================================================
echo  Setup complete!
echo  Run "run.bat" to start the application.
echo ================================================
pause
