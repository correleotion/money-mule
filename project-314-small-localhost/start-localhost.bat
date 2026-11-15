@echo off
setlocal
cd /d "%~dp0"
py -3 --version >nul 2>&1
if not errorlevel 1 (
    py -3 "%~dp0serve.py"
    goto done
)
python --version >nul 2>&1
if not errorlevel 1 (
    python "%~dp0serve.py"
    goto done
)
echo Python 3 was not found.
echo Install Python 3, then run this file again.
echo Or open index.html directly without localhost.
:done
pause
