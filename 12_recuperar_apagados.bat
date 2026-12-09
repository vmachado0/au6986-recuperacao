@echo off
cd /d "%~dp0"
"%~dp0venv\Scripts\python.exe" -u "%~dp0au6986_recuperar_apagados.py" >> "%~dp0log_12_apagados.txt" 2>&1
"%~dp0venv\Scripts\python.exe" -u "%~dp0au6986_verificar.py" apagados >> "%~dp0log_12_apagados.txt" 2>&1
