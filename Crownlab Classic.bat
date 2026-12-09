@echo off
chcp 65001 >nul
cd /d "%~dp0app"
set CF_UI=classic
"%~dp0runtime\python\python.exe" src\main.py --gui
if errorlevel 1 pause
