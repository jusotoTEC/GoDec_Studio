@echo off
call "%~dp0run_app.bat" --install
if errorlevel 1 exit /b 1
echo Installation verified. Open run_app.bat.
set /p "WAIT=Press Enter to close this window."
