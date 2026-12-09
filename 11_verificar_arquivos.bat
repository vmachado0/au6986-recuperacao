@echo off
cd /d "%~dp0"
echo === verificar (%date% %time%) === >> "%~dp0log_11_verificar.txt"
"%~dp0venv\Scripts\python.exe" -u "%~dp0au6986_verificar.py" arquivos >> "%~dp0log_11_verificar.txt" 2>&1
echo === fim === >> "%~dp0log_11_verificar.txt"
