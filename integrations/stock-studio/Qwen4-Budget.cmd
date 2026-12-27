@echo off
setlocal
"%~dp0runtime\python.exe" -I -B -u "%~dp0runtime\probe70.py" --qwen-budget
set "result=%ERRORLEVEL%"
pause
exit /b %result%
