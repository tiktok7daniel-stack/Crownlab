@echo off
setlocal
cd /d "%~dp0"
if not exist "upstream\firstlight\launch_interface.cmd" (
  echo FirstLight source is missing. Run scripts\prepare_source.ps1 first.
  exit /b 1
)
if exist "upstream\firstlight\.venv\Scripts\python.exe" (
  "upstream\firstlight\.venv\Scripts\python.exe" scripts\apply_english.py
) else (
  py -3.12 scripts\apply_english.py
)
if errorlevel 1 exit /b 1
cd /d "%~dp0upstream\firstlight"
call launch_interface.cmd %*
exit /b %ERRORLEVEL%
