@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Instalando lo que necesita el cargador...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo ERROR: no se ha podido instalar. Comprueba que Python esta instalado
  echo y que marcaste "Add Python to PATH" al instalarlo.
) else (
  echo.
  echo Listo. Ahora abre cargar.bat
)
pause
