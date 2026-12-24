@echo off
title KTB Media Downloader v3.0 — Update yt-dlp
cd /d "%~dp0"

set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"

echo Updating yt-dlp[default] (including yt-dlp-ejs)...
"%PY%" -m pip install --upgrade "yt-dlp[default]"
if errorlevel 1 (
    echo [ERROR] Update failed.
    pause
    exit /b 1
)

echo.
echo Done! Restart run.bat to use the updated yt-dlp.
pause
