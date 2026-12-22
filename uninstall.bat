@echo off
setlocal EnableExtensions
title Noor al-Qalb - uninstall
echo.
echo  Noor al-Qalb - uninstall
echo  (removes the shortcuts and stops the engine; your files stay)
echo.

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "foreach ($p in @((Join-Path ([Environment]::GetFolderPath('Startup')) 'Noor al-Qalb.lnk'), (Join-Path ([Environment]::GetFolderPath('Startup')) 'Noor Wallpaper.lnk'), (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Set Mood.lnk'))) { if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p; Write-Host ('  removed ' + $p) } };" ^
  "$procs = Get-CimInstance Win32_Process -Filter \"Name LIKE 'python%%'\" | Where-Object { $_.CommandLine -like '*engine.py*' -and ($_.CommandLine -like '*NoorWallpaper*' -or $_.CommandLine -like '*noor-al-qalb*') };" ^
  "foreach ($x in $procs) { Stop-Process -Id $x.ProcessId -Force; Write-Host ('  stopped engine (pid ' + $x.ProcessId + ')') };" ^
  "if (-not $procs) { Write-Host '  engine was not running' }"

echo.
echo  Done. The current wallpaper stays until you change it in Windows Settings.
echo.
if not "%~1"=="/quiet" pause
endlocal
