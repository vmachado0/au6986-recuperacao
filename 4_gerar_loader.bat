@echo off
cd /d "%~dp0"
echo === gerar_loader (%date% %time%) === >> "%~dp0log_4_gerar_loader.txt"
"%~dp0venv\Scripts\python.exe" -u "%~dp0au6986_gerar_loader.py"  >> "%~dp0log_4_gerar_loader.txt" 2>&1
echo === fim === >> "%~dp0log_4_gerar_loader.txt"
