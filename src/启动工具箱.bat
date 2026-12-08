@echo off
chcp 65001 >nul
cd /d "%~dp0"
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw.exe "app.py"
    exit /b
)
start "" python.exe "app.py"
