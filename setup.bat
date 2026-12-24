@echo off
title KTB Media Downloader v3.0 — Setup
cd /d "%~dp0"

echo [1/3] Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo [LOI] Chua cai Python hoac chua them vao PATH.
    echo Download: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [2/3] Setting up virtual environment (.venv) and dependencies...
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
)
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install --upgrade -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)

echo [3/3] Checking optional external tools (FFmpeg / JS runtime)...
set "MISSING="
where ffmpeg >nul 2>&1 || if not exist "bin\ffmpeg.exe" (
    echo   [WARN] FFmpeg not found. Recommended: winget install Gyan.FFmpeg
    set "MISSING=1"
)
set "HAS_JS="
where deno >nul 2>&1 && set "HAS_JS=1"
where node >nul 2>&1 && set "HAS_JS=1"
if exist "bin\deno.exe" set "HAS_JS=1"
if exist "bin\node.exe" set "HAS_JS=1"
if not defined HAS_JS (
    echo   [WARN] No JS runtime ^(Deno/Node^) found. Recommended: winget install DenoLand.Deno
    set "MISSING=1"
)

echo.
if defined MISSING (
    echo Setup finished with warnings. Run run.bat to start KTB Media Downloader v3.0.
) else (
    echo Setup complete! Run run.bat to launch KTB Media Downloader v3.0.
)
pause
