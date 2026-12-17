@echo off
rem OS Starter Kit: opens the setup page in your browser (checklist, guide, questions, build).
if not exist "%~dp0wizard\server.py" (
  echo.
  echo The kit has to be unzipped before it can run.
  echo   1. Close this window.
  echo   2. Right-click the OS Starter Kit zip file, choose "Extract All", then click Extract.
  echo   3. Open the new folder and double-click "Start Here" there.
  echo.
  pause
  goto :eof
)
rem Check that Python really runs (3.8 or newer): a PC without Python still has the Microsoft Store's
rem "python" shortcut, which only prints a message.
set "OSKIT_PYCHECK=import sys; sys.exit(sys.version_info < (3, 8))"
pythonw -c "%OSKIT_PYCHECK%" >nul 2>&1 && (start "" pythonw "%~dp0wizard\server.py" --open & goto :eof)
pyw -3 -c "%OSKIT_PYCHECK%" >nul 2>&1 && (start "" pyw -3 "%~dp0wizard\server.py" --open & goto :eof)
python -c "%OSKIT_PYCHECK%" >nul 2>&1 && (start "" /min python "%~dp0wizard\server.py" --open & goto :eof)
echo.
echo Python isn't installed yet (or it's older than 3.8). It's free and it runs this setup.
echo   1. Your browser will open the Python download page.
echo   2. Download Python 3 and run the installer.
echo   3. On the first screen, tick "Add python.exe to PATH", then click Install Now.
echo   4. Double-click "Start Here" again.
echo.
if not defined OSKIT_NO_OPEN start "" https://www.python.org/downloads/
pause
