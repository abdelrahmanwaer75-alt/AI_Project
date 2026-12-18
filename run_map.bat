@echo off
rem Starts the Alamein street map and opens it in Google Chrome.
rem Double-click this file. It runs run_map.ps1 next to it, which starts a
rem small local web server with Python 3, waits until the server answers,
rem opens the map in Chrome, and stops the server when this window closes.
setlocal
title Alamein map

set "PS=powershell"
where powershell >nul 2>nul || set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"

"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_map.ps1" %*
set "CODE=%ERRORLEVEL%"

if not "%CODE%"=="0" (
  echo.
  echo Press any key to close this window.
  pause >nul
)

endlocal & exit /b %CODE%
