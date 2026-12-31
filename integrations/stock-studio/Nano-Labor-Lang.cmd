@echo off
setlocal
"%~dp0runtime\python.exe" -I -B -u "%~dp0runtime\probe70.py" --lab87 --long-context
set "result=%ERRORLEVEL%"
pause
exit /b %result%
