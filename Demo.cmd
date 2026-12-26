@echo off
setlocal
cd /d "%~dp0"
call "Start Viral Coach.cmd" --demo
set "result=%errorlevel%"
if /i not "%~1"=="--no-pause" pause
exit /b %result%
