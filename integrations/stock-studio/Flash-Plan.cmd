@echo off
setlocal
"%~dp0runtime\python.exe" -I -B -u "%~dp0runtime\probe70.py" --flash-plan
set "result=%ERRORLEVEL%"
pause
exit /b %result%
