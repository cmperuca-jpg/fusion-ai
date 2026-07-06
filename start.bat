@echo off
chcp 65001 >nul
title Fusion AI Professional v1.0
cd /d "%~dp0"
if not exist .venv\Scripts\activate.bat (
  echo Ambiente virtual nao encontrado. Execute install.bat primeiro.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
echo =====================================
python --version
echo =====================================
python -X dev -u -m app.main
echo.
echo Programa finalizado.
pause
