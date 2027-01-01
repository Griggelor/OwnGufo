@echo off
setlocal
"%~dp0runtime\python.exe" -I -B -u "%~dp0runtime\bench89.py" --experiment plain
set "result=%ERRORLEVEL%"
pause
exit /b %result%
