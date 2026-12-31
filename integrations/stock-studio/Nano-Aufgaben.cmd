@echo off
setlocal
"%~dp0runtime\python.exe" -I -B -u "%~dp0runtime\workloads88.py"
set "result=%ERRORLEVEL%"
pause
exit /b %result%
