@echo off
cd /d "%~dp0"
echo === mapear (%date% %time%) === >> "%~dp0log_7_mapear.txt"
"%~dp0venv\Scripts\python.exe" -u "%~dp0au6986_etapa5_windows.py"  >> "%~dp0log_7_mapear.txt" 2>&1
echo === fim === >> "%~dp0log_7_mapear.txt"
