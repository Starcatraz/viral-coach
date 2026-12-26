@echo off
setlocal
cd /d "%~dp0"
set "VC_APP=desktop.py"
set "VC_WINDOW_CHECK="
if /i "%~1"=="--window-check" set "VC_WINDOW_CHECK=1"
if /i "%~1"=="--demo" set "VC_APP=run.py"
set "VC_EXE="
call :probe "%~dp0.venv\Scripts\python.exe"
if defined VC_EXE goto local
for %%V in (315 314 313 312) do (
    call :probe "%LocalAppData%\Programs\Python\Python%%V\python.exe"
    if defined VC_EXE goto local
)
py -3 -B -c "import sys,tkinter; sys.exit(sys.version_info[:2] < (3,12))" >nul 2>&1
if not errorlevel 1 goto launcher
for /f "delims=" %%P in ('%SystemRoot%\System32\where.exe $PATH:python.exe 2^>nul') do (
    if /i not "%%P"=="%LocalAppData%\Microsoft\WindowsApps\python.exe" call :probe "%%P"
    if defined VC_EXE goto local
)
echo Viral Coach needs Python 3.12 or later with Tcl/Tk.
echo Open README.md for setup. Nothing was installed or sent.
if "%~1"=="" pause
exit /b 1
:probe
if not exist "%~1" exit /b 1
"%~1" -I -B -c "import sys,tkinter; sys.exit(sys.version_info[:2] < (3,12))" >nul 2>&1
if not errorlevel 1 set "VC_EXE=%~1"
exit /b 0
:launcher
py -3 -B "%VC_APP%"
goto done
:local
"%VC_EXE%" -B "%VC_APP%"
:done
set "result=%errorlevel%"
if not "%result%"=="0" if "%~1"=="" (
    echo Cannot start Viral Coach. See README.md.
    pause
)
exit /b %result%
