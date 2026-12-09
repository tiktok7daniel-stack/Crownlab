@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\AI\FirstLight-CR-Next\ui\visual-english\Launch.ps1" %*
exit /b %ERRORLEVEL%
