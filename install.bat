@echo off
setlocal EnableExtensions
title Noor al-Qalb - install
cd /d "%~dp0"
set "NW_DIR=%~dp0"
set "NW_DIR=%NW_DIR:~0,-1%"

echo.
echo  Noor al-Qalb - install (no admin needed)
echo  -----------------------------------------

rem 1. find Python 3.10+
set "PY="
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1 && set "PY=python"
if not defined PY (
    py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1 && set "PY=py -3"
)
if not defined PY (
    echo.
    echo  Python 3.10 or newer was not found.
    echo  Install it from https://www.python.org/downloads/windows/
    echo  and tick "Add python.exe to PATH" during setup, then run install.bat again.
    echo.
    pause
    exit /b 1
)
for /f "usebackq delims=" %%i in (`%PY% -c "import sys,os; print(os.path.join(os.path.dirname(sys.executable), 'pythonw.exe'))"`) do set "NW_PYW=%%i"
if not exist "%NW_PYW%" (
    echo  Could not find pythonw.exe next to your Python. Reinstall Python from python.org.
    pause
    exit /b 1
)
for /f "usebackq delims=" %%i in (`%PY% -c "import sys; print(sys.version.split()[0])"`) do echo  Python %%i found.

rem 2. dependencies
echo  Installing dependencies...
%PY% -m pip install --user --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 (
    rem inside a virtualenv --user is not allowed; try a normal install
    %PY% -m pip install --disable-pip-version-check -q -r requirements.txt
    if errorlevel 1 (
        echo  pip install failed. See the messages above.
        pause
        exit /b 1
    )
)

rem 3. shortcuts (Startup: engine, Desktop: Set Mood)
echo  Creating shortcuts...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ErrorActionPreference='Stop'; $q=[char]34; $s=New-Object -ComObject WScript.Shell; $d=$env:NW_DIR;" ^
  "$a=$s.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Startup')) 'Noor al-Qalb.lnk'));" ^
  "$a.TargetPath=$env:NW_PYW; $a.Arguments=$q+(Join-Path $d 'engine.py')+$q; $a.WorkingDirectory=$d; $a.Description='Noor al-Qalb engine'; $a.Save();" ^
  "$old=Join-Path ([Environment]::GetFolderPath('Startup')) 'Noor Wallpaper.lnk'; if (Test-Path -LiteralPath $old) { Remove-Item -LiteralPath $old };" ^
  "$b=$s.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Set Mood.lnk'));" ^
  "$b.TargetPath=$env:NW_PYW; $b.Arguments=$q+(Join-Path $d 'mood.pyw')+$q; $b.WorkingDirectory=$d; $b.Description='Noor al-Qalb - set mood'; $b.Save()"
if errorlevel 1 (
    echo  Could not create shortcuts.
    pause
    exit /b 1
)

rem 4. start the engine now (it exits by itself if one is already running)
echo  Starting the engine...
start "" "%NW_PYW%" "%NW_DIR%\engine.py"

echo.
echo  Done. Your wallpaper will change in a few seconds.
echo  Use the "Set Mood" shortcut on your Desktop to pick a mood.
echo.
if not "%~1"=="/quiet" pause
endlocal
