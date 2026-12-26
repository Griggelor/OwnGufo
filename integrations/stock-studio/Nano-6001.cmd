@echo off
setlocal
"%~dp0runtime\python.exe" -I -B -u "%~dp0runtime\probe70.py" --compare-6001
set "result=%ERRORLEVEL%"
pause
exit /b %result%
