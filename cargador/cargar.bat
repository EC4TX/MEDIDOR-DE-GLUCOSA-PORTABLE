@echo off
cd /d "%~dp0"
python cargador_glucosa.py %*
if errorlevel 1 pause
