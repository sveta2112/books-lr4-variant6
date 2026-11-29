@echo off
chcp 65001 >nul
cd /d "%~dp0" || exit /b 1
setlocal
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if not errorlevel 1 (
    py -3 main.py %*
    goto result
)
for /f "delims=" %%D in ('dir /b /ad /o-n "%UserProfile%\AppData\Local\Programs\Python\Python3*" 2^>nul') do (
    "%UserProfile%\AppData\Local\Programs\Python\%%D\python.exe" -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
    if not errorlevel 1 (
        "%UserProfile%\AppData\Local\Programs\Python\%%D\python.exe" main.py %*
        goto result
    )
)
python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if not errorlevel 1 (
    python main.py %*
    goto result
)
echo Python 3.10 or newer is required.
pause
exit /b 1

:result
if errorlevel 1 (
    pause
    exit /b 1
)
exit /b 0
