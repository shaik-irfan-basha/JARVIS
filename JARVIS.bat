@echo off
SETLOCAL EnableDelayedExpansion
TITLE J.A.R.V.I.S - INTELLIGENT LAUNCHER
COLOR 0B

:: ============================================================================
::           J.A.R.V.I.S - INTELLIGENT AUTO-LAUNCHER
::           Created by Shaik Irfan Basha
:: ============================================================================

echo.
echo  ========================================================================
echo.
echo       JARVIS - Just A Rather Very Intelligent System
echo       Created by Shaik Irfan Basha
echo.
echo  ========================================================================
echo.

set "PROJECT_ROOT=%~dp0"
cd /d "%PROJECT_ROOT%"
set "VENV_PATH=%PROJECT_ROOT%venv"
set "PYTHON_EXE=%VENV_PATH%\Scripts\python.exe"
set "PIP_EXE=%VENV_PATH%\Scripts\pip.exe"
set "ACTIVATE=%VENV_PATH%\Scripts\activate.bat"

set JARVIS_GUI=1
set LIVEKIT_LLM_MODEL=gemini-2.5-flash-native-audio-preview-12-2025
set LIVEKIT_VOICE_NAME=Charon
set LLM_TEMPERATURE=0.8

echo  [JARVIS] Running intelligent pre-flight checks...
echo.

:: STEP 1: Python
echo  [1/6] Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo        [ERROR] Python not found!
    pause
    exit /b 1
)
echo        [OK] Python found

:: STEP 2: Virtual Environment
echo.
echo  [2/6] Checking virtual environment...
if exist "%ACTIVATE%" (
    echo        [OK] venv exists - SKIPPING
) else (
    echo        [INFO] Creating venv...
    python -m venv venv
    echo        [OK] venv created
)

:: STEP 3: Activate
echo.
echo  [3/6] Activating environment...
call "%ACTIVATE%"
echo        [OK] Activated

:: STEP 4: pip
echo.
echo  [4/6] Checking pip...
"%PYTHON_EXE%" -m pip install --upgrade pip --quiet 2>nul
echo        [OK] pip ready

:: STEP 5: Requirements
echo.
echo  [5/6] Checking dependencies...
"%PYTHON_EXE%" -c "import livekit" >nul 2>&1
if errorlevel 1 (
    echo        [INFO] Installing dependencies...
    "%PIP_EXE%" install -r requirements.txt
    echo        [OK] Installed
) else (
    echo        [OK] Dependencies ready - SKIPPING
)

:: STEP 6: .env
echo.
echo  [6/6] Checking API keys...
if not exist ".env" (
    if exist ".env.example" (
        copy .env.example .env >nul
        echo        [WARNING] Created .env - please add your API keys!
        notepad .env
        pause
        exit /b 0
    )
)
echo        [OK] .env exists

:: Launch
echo.
echo  ========================================================================
echo   [OK] All checks passed - Starting JARVIS...
echo  ========================================================================
echo.

"%PYTHON_EXE%" jarvis.py console

echo.
echo  [JARVIS] Session ended.
pause
ENDLOCAL
exit /b 0
