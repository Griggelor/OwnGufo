@echo off
setlocal
"%~dp0runtime\python.exe" -I -B -u "%~dp0runtime\bench89.py" --long-context
set "result=%ERRORLEVEL%"
pause
exit /b %result%
