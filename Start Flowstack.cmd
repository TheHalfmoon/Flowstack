@echo off
setlocal
cd /d "%~dp0"
python -B -X utf8 app.py --open
if errorlevel 1 pause
endlocal
