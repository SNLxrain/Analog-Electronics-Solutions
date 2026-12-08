@echo off
setlocal
cd /d "%~dp0"
set MPMATH_NOGMPY=1
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
chcp 65001 >nul

if exist "D:\anaconda3\python.exe" (
    "D:\anaconda3\python.exe" "run_server.py"
) else if exist "%USERPROFILE%\anaconda3\python.exe" (
    "%USERPROFILE%\anaconda3\python.exe" "run_server.py"
) else (
    python "run_server.py"
)

if errorlevel 1 (
    echo.
    echo [ERROR] Server exited with an error. See message above.
    pause
)
