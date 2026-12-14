@echo off
setlocal
cd /d "%~dp0"

set ICON=%~dp0goblin.ico
set ENTRY=%~dp0src\maintenance_goblin.py
set VERFILE=%~dp0versionfile.txt
set PYTHON=%~dp0.venv\Scripts\python.exe

if not exist "%PYTHON%" set PYTHON=python

rem Generate a spec from the entry point each time; do not recursively delete
rem unrelated contents of build/dist. PyInstaller handles its own clean cache.

"%PYTHON%" -m PyInstaller ^
  --onefile ^
  --noupx ^
  --windowed ^
  --manifest "%~dp0app.manifest" ^
  --name "MaintenanceGoblin" ^
  --icon "%ICON%" ^
  --add-data "%ICON%;." ^
  --add-data "%~dp0src\assets;assets" ^
  --version-file "%VERFILE%" ^
  --noconfirm ^
  --clean ^
  "%ENTRY%"

set BUILD_RESULT=%ERRORLEVEL%
endlocal & exit /b %BUILD_RESULT%
