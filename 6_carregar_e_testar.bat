@echo off
cd /d "%~dp0"
echo === carregar (%date% %time%) === >> "%~dp0log_6_carregar_e_testar.txt"
"%~dp0venv\Scripts\python.exe" -u "%~dp0au6986_etapa4_windows.py"  >> "%~dp0log_6_carregar_e_testar.txt" 2>&1
echo === fim === >> "%~dp0log_6_carregar_e_testar.txt"
