@echo off
chcp 65001 >nul
cd /d "%~dp0" || exit /b 1
setlocal
set "PYTHONIOENCODING=utf-8"
if exist "%LocalAppData%\Programs\Python\Python313\python.exe" (
    "%LocalAppData%\Programs\Python\Python313\python.exe" main.py %*
) else (
    py -3 --version >nul 2>&1
    if errorlevel 1 (
        python main.py %*
    ) else (
        py -3 main.py %*
    )
)
if errorlevel 1 pause
