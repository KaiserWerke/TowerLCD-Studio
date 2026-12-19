@echo off
if exist "%LOCALAPPDATA%\TowerLCD\runtime\Scripts\pythonw.exe" (
 start "" "%LOCALAPPDATA%\TowerLCD\runtime\Scripts\pythonw.exe" "%LOCALAPPDATA%\TowerLCD\app\tower.py"
) else (
 py -3.12 "%LOCALAPPDATA%\TowerLCD\app\tower.py"
)
