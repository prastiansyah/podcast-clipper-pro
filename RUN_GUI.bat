@echo off
title Podcast Clipper GUI
echo.
echo ======================================
echo   Podcast Clipper - Loading...
echo ======================================
echo.

set PY311=
py -3.11 --version >nul 2>&1
if not errorlevel 1 (set PY311=py -3.11 & goto :found)
if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" (set PY311="%LOCALAPPDATA%\Programs\Python\Python311\python.exe" & goto :found)
if exist "C:\Python311\python.exe" (set PY311=C:\Python311\python.exe & goto :found)

echo Python 3.11 tidak ditemukan!
pause & exit /b 1

:found
echo Menggunakan: %PY311%
echo.
echo Installing dependencies...
%PY311% -m pip install openai-whisper customtkinter --quiet
echo Dependencies OK
echo.
echo Starting GUI...
echo ──────────────────────────────────────
%PY311% gui.py
echo.
echo ──────────────────────────────────────
if exist crash_log.txt (echo CRASH LOG: & type crash_log.txt) else (echo Selesai.)
echo.
pause
