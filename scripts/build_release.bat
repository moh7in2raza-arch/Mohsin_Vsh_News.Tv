@echo off
setlocal
set "SCRIPT=%~dp0..\tools\build_exe.ps1"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%"
if errorlevel 1 exit /b %errorlevel%
exit /b 0
