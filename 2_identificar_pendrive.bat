@echo off
cd /d "%~dp0"
echo === identificar (%date% %time%) === >> "%~dp0log_2_identificar.txt"
"%~dp0venv\Scripts\python.exe" -u "%~dp0au6986_etapa1_windows.py"  >> "%~dp0log_2_identificar.txt" 2>&1
echo === fim === >> "%~dp0log_2_identificar.txt"
