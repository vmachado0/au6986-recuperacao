@echo off
cd /d "%~dp0"
echo === reconstruir (%date% %time%) === >> "%~dp0log_9_reconstruir.txt"
"%~dp0venv\Scripts\python.exe" -u "%~dp0au6986_reconstruir.py"  >> "%~dp0log_9_reconstruir.txt" 2>&1
echo === fim === >> "%~dp0log_9_reconstruir.txt"
