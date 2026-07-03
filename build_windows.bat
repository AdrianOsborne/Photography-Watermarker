@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo Python was not found.
    echo Install Python 3.11 or newer, then run this file again.
    echo Make sure you tick "Add python.exe to PATH" during install.
    pause
    exit /b 1
)

if not exist venv (
    python -m venv venv
    if errorlevel 1 (
        echo Failed to create the virtual environment.
        pause
        exit /b 1
    )
)

call venv\Scripts\activate.bat
if errorlevel 1 (
    echo Failed to activate the virtual environment.
    pause
    exit /b 1
)

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m PyInstaller --noconfirm --clean --onefile --windowed --name PhotoSampleWatermarker app.py

if exist "dist\PhotoSampleWatermarker.exe" (
    echo.
    echo Build complete.
    echo EXE location: %cd%\dist\PhotoSampleWatermarker.exe
    echo.
    echo You can send that EXE to clients. They do not need Python installed.
) else (
    echo.
    echo Build failed. Check the messages above.
)

pause
