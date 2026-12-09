@echo off
cd /d "%~dp0"
echo === ler_memoria (%date% %time%) === >> "%~dp0log_5_ler_memoria.txt"
"%~dp0venv\Scripts\python.exe" -u "%~dp0au6986_etapa3_windows.py"  >> "%~dp0log_5_ler_memoria.txt" 2>&1
echo === fim === >> "%~dp0log_5_ler_memoria.txt"
