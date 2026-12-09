@echo off
cd /d "%~dp0"
echo === fotos (%date% %time%) === >> "%~dp0log_13_fotos.txt"
"%~dp0venv\Scripts\python.exe" -u "%~dp0au6986_juntar_fotos.py"  >> "%~dp0log_13_fotos.txt" 2>&1
echo === fim === >> "%~dp0log_13_fotos.txt"
