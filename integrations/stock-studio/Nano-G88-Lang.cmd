@echo off
setlocal
"%~dp0runtime\python.exe" -I -B -u "%~dp0runtime\probe70.py" --lab88 observe --long-context
set "result=%ERRORLEVEL%"
pause
exit /b %result%
