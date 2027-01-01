@echo off
setlocal
"%~dp0runtime\python.exe" -I -B -u "%~dp0runtime\continuation88.py" --cache-wide
set "result=%ERRORLEVEL%"
pause
exit /b %result%
