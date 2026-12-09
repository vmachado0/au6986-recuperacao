@echo off
cd /d "%~dp0"
echo === copiar (%date% %time%) === >> "%~dp0log_8_copiar_nand.txt"
"%~dp0venv\Scripts\python.exe" -u "%~dp0au6986_etapa6_windows.py"  >> "%~dp0log_8_copiar_nand.txt" 2>&1
echo === fim === >> "%~dp0log_8_copiar_nand.txt"
