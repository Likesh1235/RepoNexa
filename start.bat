@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 app.py
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo Python 3.10 or later is required.
    start "" "https://www.python.org/downloads/windows/"
    pause
    exit /b 1
  )
  python app.py
)
if errorlevel 1 pause
