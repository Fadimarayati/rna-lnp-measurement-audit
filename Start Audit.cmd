@echo off
setlocal
cd /d "%~dp0"
where python.exe >nul 2>nul
if errorlevel 1 goto use_launcher
python.exe -B app.py serve --open
goto finished
:use_launcher
py -3 -B app.py serve --open
:finished
if errorlevel 1 pause

