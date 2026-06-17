@echo off
setlocal enabledelayedexpansion

:: ============================================================
:: DPTCore Setup Script
:: Downloads and configures a portable Python environment
:: with all required dependencies (PsychoPy, pygame, etc.)
:: ============================================================

set PYTHON_VERSION=3.10.11
set PYTHON_DIR=%~dp0runtime\python
set PYTHON_EXE=%PYTHON_DIR%\python.exe
set PYTHON_ZIP=python-%PYTHON_VERSION%-embed-amd64.zip
set PYTHON_URL=https://www.python.org/ftp/python/%PYTHON_VERSION%/%PYTHON_ZIP%
set GET_PIP_URL=https://bootstrap.pypa.io/get-pip.py
set TEMP_DIR=%~dp0runtime\temp

echo ============================================================
echo  DPTCore Environment Setup
echo ============================================================
echo.

:: Check if Python is already set up
if exist "%PYTHON_EXE%" (
    echo Python environment already exists at:
    echo   %PYTHON_DIR%
    echo.
    echo Checking for missing packages...
    goto install_packages
)

:: Create directories
echo Creating directories...
if not exist "%PYTHON_DIR%" mkdir "%PYTHON_DIR%"
if not exist "%TEMP_DIR%" mkdir "%TEMP_DIR%"

:: Download Python embeddable package
echo.
echo [1/4] Downloading Python %PYTHON_VERSION% embeddable package...
echo       Source: %PYTHON_URL%
echo       This is a ~15 MB download.
echo.
powershell -Command "& {[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; $ProgressPreference = 'SilentlyContinue'; Invoke-WebRequest -Uri '%PYTHON_URL%' -OutFile '%TEMP_DIR%\%PYTHON_ZIP%'}"
if errorlevel 1 (
    echo.
    echo ERROR: Failed to download Python.
    echo Please check your internet connection and try again.
    goto cleanup_error
)
echo       Done.

:: Extract Python
echo.
echo [2/4] Extracting Python...
powershell -Command "& {Expand-Archive -Path '%TEMP_DIR%\%PYTHON_ZIP%' -DestinationPath '%PYTHON_DIR%' -Force}"
if errorlevel 1 (
    echo ERROR: Failed to extract Python.
    goto cleanup_error
)
echo       Done.

:: Enable site-packages by modifying the ._pth file
:: The embeddable Python disables site-packages by default.
:: We need to uncomment "import site" so pip-installed packages work.
echo.
echo [3/4] Configuring Python for package support...
powershell -Command "& {$pth = Get-ChildItem '%PYTHON_DIR%' -Filter 'python*._pth' | Select-Object -First 1; if ($pth) { $content = Get-Content $pth.FullName; $content = $content -replace '#import site', 'import site'; Set-Content $pth.FullName $content; Write-Host '       Modified:' $pth.Name } else { Write-Host 'WARNING: Could not find ._pth file' }}"

:: Download and install pip
echo.
echo       Downloading pip installer...
powershell -Command "& {[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; $ProgressPreference = 'SilentlyContinue'; Invoke-WebRequest -Uri '%GET_PIP_URL%' -OutFile '%TEMP_DIR%\get-pip.py'}"
if errorlevel 1 (
    echo ERROR: Failed to download get-pip.py.
    goto cleanup_error
)

echo       Installing pip...
"%PYTHON_EXE%" "%TEMP_DIR%\get-pip.py" --no-warn-script-location >nul 2>&1
if errorlevel 1 (
    echo ERROR: Failed to install pip.
    goto cleanup_error
)
echo       Done.

:: Add project root to Python's search path so it can find Script.py
echo       Adding project root to Python path...
echo ../../../.. > "%PYTHON_DIR%\Lib\site-packages\dptcore.pth"

:install_packages
:: Install required packages
echo.
echo [4/4] Installing required packages...
echo       This may take several minutes on first run.
echo       PsychoPy and its dependencies are large (~500 MB).
echo.
"%PYTHON_EXE%" -m pip install -r "%~dp0requirements.txt" --no-warn-script-location
if errorlevel 1 (
    echo.
    echo ERROR: Failed to install one or more packages.
    echo Please check the error messages above.
    goto cleanup_error
)

:: Cleanup temp files
echo.
echo Cleaning up temporary files...
if exist "%TEMP_DIR%" rmdir /s /q "%TEMP_DIR%"

echo.
echo ============================================================
echo  Setup complete!
echo  Run RunExperiment.bat to start the experiment.
echo ============================================================
echo.
pause
exit /b 0

:cleanup_error
echo.
echo ============================================================
echo  Setup FAILED. See error messages above.
echo ============================================================
echo.
echo Tips:
echo  - Check your internet connection
echo  - Make sure no antivirus is blocking downloads
echo  - Try running this script as administrator
echo  - To start fresh, delete the "runtime" folder and retry
echo.
if exist "%TEMP_DIR%" rmdir /s /q "%TEMP_DIR%"
pause
exit /b 1
