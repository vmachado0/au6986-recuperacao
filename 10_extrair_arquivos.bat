@echo off
cd /d "%~dp0"
echo === extrair (%date% %time%) === >> "%~dp0log_10_extrair.txt"
"%~dp0venv\Scripts\python.exe" -u "%~dp0au6986_extrair_arquivos.py"  >> "%~dp0log_10_extrair.txt" 2>&1
echo === fim === >> "%~dp0log_10_extrair.txt"
