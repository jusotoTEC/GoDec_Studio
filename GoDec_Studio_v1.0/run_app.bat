@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PYTHONHOME="
set "PYTHONPATH="
set "TCL_LIBRARY="
set "TK_LIBRARY="
set "GD=%LOCALAPPDATA%\GoDec_Benchmark_Studio\v1.0\venv\Scripts\python.exe"
if exist "%GD%" (
  "%GD%" -I -c "import sys" >nul 2>&1
  if not errorlevel 1 goto local
)
py -3 -I -c "import sys" >nul 2>&1
if not errorlevel 1 goto launcher
python -I -c "import sys" >nul 2>&1
if errorlevel 1 goto missing
python -I start_windows.py %1
goto done
:local
"%GD%" -I start_windows.py %1
goto done
:launcher
py -3 -I start_windows.py %1
goto done
:missing
echo Install 64-bit Python 3.13 with Tcl/Tk and the Python launcher.
echo https://www.python.org/downloads/windows/
set /p "WAIT=Press Enter to close this window."
popd
exit /b 1
:done
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" set /p "WAIT=Press Enter to close this window."
popd
exit /b %RC%
