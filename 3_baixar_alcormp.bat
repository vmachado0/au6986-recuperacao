@echo off
cd /d "%~dp0"
set LOG="%~dp0baixar_log.txt"
echo === baixar AlcorMP (%date% %time%) === > %LOG%
if not exist "%~dp0alcormp" mkdir "%~dp0alcormp"
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol='Tls12'; $f=Join-Path '%~dp0alcormp' 'AlcorMP_AU698x_3.0.2.173.MD.7z'; Invoke-WebRequest 'https://flashboot.ru/files/file/1/download/alcormp_au698x_302173md_01a/' -OutFile $f -UserAgent 'Mozilla/5.0'; 'bytes: '+(Get-Item $f).Length; 'sha256: '+(Get-FileHash $f).Hash" >> %LOG% 2>&1
echo === fim === >> %LOG%
