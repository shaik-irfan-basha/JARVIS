@echo off
REM JARVIS Build Script - PyInstaller
REM ===================================

echo ========================================================================
echo        JARVIS - Build Script
echo        Created by Shaik Irfan Basha
echo ========================================================================
echo.

REM Check for virtual environment
if exist "venv\Scripts\activate.bat" (
    echo [1/4] Activating virtual environment...
    call venv\Scripts\activate.bat
) else (
    echo [WARNING] No virtual environment found. Using system Python.
)

REM Install PyInstaller if not present
echo [2/4] Checking PyInstaller...
pip show pyinstaller >nul 2>&1
if %errorlevel% neq 0 (
    echo       Installing PyInstaller...
    pip install pyinstaller
)

REM Clean previous builds
echo [3/4] Cleaning previous builds...
if exist "build" rmdir /s /q build
if exist "dist" rmdir /s /q dist

REM Build JARVIS
echo [4/4] Building JARVIS executable...
echo.
pyinstaller jarvis.spec --clean

echo.
echo ========================================================================
if exist "dist\JARVIS.exe" (
    echo [SUCCESS] Build complete!
    echo Executable: dist\JARVIS.exe
) else (
    echo [ERROR] Build failed. Check the output above for errors.
)
echo ========================================================================

pause
