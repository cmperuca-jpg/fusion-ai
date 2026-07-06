@echo off
chcp 65001 >nul
cd /d "%~dp0"
call .venv\Scripts\activate.bat
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name FusionAIProfessional app\main.py
echo EXE gerado em dist\FusionAIProfessional.exe
pause
