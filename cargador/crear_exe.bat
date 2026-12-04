@echo off
REM Crea cargador_glucosa.exe (no hace falta Python para usarlo) en la carpeta dist
cd /d "%~dp0"
python -m pip install pyinstaller
python -m PyInstaller --onefile --windowed --name cargador_glucosa --collect-data esptool cargador_glucosa.py
echo.
echo El programa esta en dist\cargador_glucosa.exe
pause
