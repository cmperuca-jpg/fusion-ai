@echo off
chcp 65001 >nul
title Instalador Fusion AI Professional v1.0
cd /d "%~dp0"
echo Instalando Fusion AI Professional v1.0...
if not exist .venv (
  python -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env (
  copy .env.example .env >nul
)
echo.
echo Instalacao concluida.
echo Configure sua chave no arquivo .env e execute start.bat.
pause
