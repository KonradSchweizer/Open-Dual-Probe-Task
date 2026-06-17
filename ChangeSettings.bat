@echo off
setlocal

:: ============================================================
:: DPTCore Settings Server
:: Double-click this file to configure the experiment in your browser.
:: ============================================================

cd /d "%~dp0"

set PYTHON_EXE=%~dp0runtime\python\python.exe

:: Check if the Python environment is set up
if not exist "%PYTHON_EXE%" (
    echo.
    echo  First-time setup: Downloading and configuring Python environment...
    echo  This only needs to happen once.
    echo.
    call "%~dp0setup.bat"
    if errorlevel 1 (
        echo.
        echo  Setup failed. Please try running setup.bat directly.
        pause
        exit /b 1
    )
)

:: Install Flask if not already available
"%PYTHON_EXE%" -c "import flask" 2>nul
if %ERRORLEVEL% neq 0 (
    echo.
    echo  Installing Flask ^(one-time^)...
    "%PYTHON_EXE%" -m pip install flask --quiet
    echo  Done.
)

echo.
echo  ==========================================
echo   Dual Probe Task - Settings Server
echo  ==========================================
echo.
echo  Open http://localhost:5001 in your browser.
echo  Press Ctrl+C to stop the server.
echo.

"%PYTHON_EXE%" "%~dp0ChangeSettings.py"
pause