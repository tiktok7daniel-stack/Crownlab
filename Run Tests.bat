@echo off
chcp 65001 >nul
cd /d "%~dp0app"
set QT_QPA_PLATFORM=offscreen
set ADB_SERVER_SOCKET=tcp:127.0.0.1:1
set CUDA_VISIBLE_DEVICES=
set PYTHONPATH=src;tests
"%~dp0runtime\python\python.exe" -m pytest -q -p no:faulthandler tests
pause
