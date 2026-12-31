@echo off
setlocal
"%~dp0runtime\python.exe" -I -B -u "%~dp0runtime\qwen88.py" --long
set "result=%ERRORLEVEL%"
pause
exit /b %result%
