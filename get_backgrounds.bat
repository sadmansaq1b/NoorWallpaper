@echo off
rem Downloads background photos into the backgrounds folder: one set per mood from
rem Wikimedia Commons, and the author's mosque photos.
rem The mosque photos come straight from Pexels (and Unsplash, opened in your browser).
setlocal
cd /d "%~dp0"

set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY (
  where py >nul 2>nul && set "PY=py -3"
)
if not defined PY (
  echo Python was not found. Install it from https://www.python.org/downloads/windows/
  echo and tick "Add python.exe to PATH", then run this again.
  pause
  exit /b 1
)

%PY% get_backgrounds.py %*
echo.
pause
