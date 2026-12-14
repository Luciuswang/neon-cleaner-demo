@echo off
setlocal
where py.exe >nul 2>&1
if errorlevel 1 goto python
py.exe -3 -I -B "%~dp0Share-Riverfall.py" %*
goto done
:python
python.exe -I -B "%~dp0Share-Riverfall.py" %*
:done
if not errorlevel 1 exit /b 0
if "%~1"=="" pause
exit /b 1
