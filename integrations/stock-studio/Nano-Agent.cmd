@echo off
setlocal
"%~dp0runtime\python.exe" -I -B -u "%~dp0runtime\probe70.py" --long-agent
set "result=%ERRORLEVEL%"
pause
exit /b %result%
