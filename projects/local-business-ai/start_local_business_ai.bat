@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if not errorlevel 1 goto use_py
where python >nul 2>nul
if not errorlevel 1 goto use_python

echo Python 3 was not found.
echo Install Python 3.11 or newer from https://www.python.org/downloads/windows/
echo Enable "Add python.exe to PATH" during installation.
goto failed

:use_py
py -3 launcher.py
if not errorlevel 1 goto done
goto failed

:use_python
python launcher.py
if not errorlevel 1 goto done
goto failed

:failed
echo.
echo Launch failed. Press any key to close this window.
pause >nul
exit /b 1

:done
exit /b 0
