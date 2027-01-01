@echo off
setlocal
cd /d "%~dp0"
echo RepoNexa Windows setup
echo This installs Git, Python 3.12, and GitHub CLI if missing via WinGet.
echo Close this window now if you do not want to install these prerequisites.
pause
where winget >nul 2>nul
if errorlevel 1 (
  echo WinGet unavailable. Install prerequisites from the official pages.
  start "" "https://git-scm.com/download/win"
  start "" "https://www.python.org/downloads/windows/"
  start "" "https://cli.github.com/"
  pause
  exit /b 1
)
where git >nul 2>nul
if errorlevel 1 winget install --id Git.Git --exact
where py >nul 2>nul
if errorlevel 1 (
  where python >nul 2>nul
  if errorlevel 1 winget install --id Python.Python.3.12 --exact
)
where gh >nul 2>nul
if errorlevel 1 winget install --id GitHub.cli --exact
echo Setup attempts finished. Close this window and reopen start.bat.
echo If a prerequisite failed, install it using its official website.
pause
