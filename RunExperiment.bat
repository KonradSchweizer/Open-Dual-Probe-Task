@echo off
setlocal

:: ============================================================
:: DPTCore Experiment Launcher
:: Double-click this file to run the experiment.
:: On first run, it will automatically set up the environment.
:: ============================================================

:: Ensure we're in the script's directory (needed for relative paths)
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

:: Run the experiment, logging all output to a file
set LOGFILE=%~dp0experiment_log.txt
echo Starting DPTCore Experiment...
echo   Log file: %LOGFILE%
echo.
"%PYTHON_EXE%" -u "%~dp0RunExperiment.py" > "%LOGFILE%" 2>&1
set EXITCODE=%errorlevel%

:: If the experiment exited with an error, show the log and keep the window open
if %EXITCODE% neq 0 (
    echo.
    echo  ======================================================
    echo  The experiment exited with an error (code: %EXITCODE%).
    echo  ======================================================
    echo.
    type "%LOGFILE%"
    echo.
    echo  Full log saved to: %LOGFILE%
    echo.
    pause
) else (
    echo  Experiment finished successfully.
)
