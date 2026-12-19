@echo off
cd /d "%~dp0"
if exist "%~dp0app\Setup.ps1" (
 powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0app\Setup.ps1" -Uninstall
) else (
 echo The TowerLCD application is not installed in this folder.
 pause
 exit /b 1
)
if errorlevel 1 pause
