@echo off
setlocal
cd /d "%~dp0"
set LOG="%~dp0preparar_log.txt"
echo === preparar (%date% %time%) === > %LOG%

echo --- pendrive Alcor (VID_058F) --- >> %LOG%
powershell -NoProfile -Command "Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like '*VID_058F*' } | Format-List FriendlyName,InstanceId,Class,Status,Service" >> %LOG% 2>&1

echo --- pythons encontrados --- >> %LOG%
where py >> %LOG% 2>&1
py -0p >> %LOG% 2>&1
where python >> %LOG% 2>&1
dir /b "%USERPROFILE%\.mamba\envs" >> %LOG% 2>&1
dir /b "%LOCALAPPDATA%\Programs\Python" >> %LOG% 2>&1
dir /b "%USERPROFILE%\anaconda3" "%USERPROFILE%\miniconda3" "%USERPROFILE%\micromamba" >> %LOG% 2>&1

set PY=
py -3 -c "import sys;print(sys.executable)" >nul 2>&1 && set PY=py -3
if not defined PY (
  python -c "import sys;print(sys.executable)" >nul 2>&1 && set PY=python
)
if not defined PY (
  echo ERRO: nenhum python utilizavel >> %LOG%
  goto fim
)
echo usando: %PY% >> %LOG%
%PY% -c "import sys;print(sys.version);print(sys.executable)" >> %LOG% 2>&1

echo --- criando ambiente isolado (venv) --- >> %LOG%
if not exist "%~dp0venv\Scripts\python.exe" %PY% -m venv "%~dp0venv" >> %LOG% 2>&1
"%~dp0venv\Scripts\python.exe" -m pip install --disable-pip-version-check pyusb libusb-package >> %LOG% 2>&1
"%~dp0venv\Scripts\python.exe" -c "import usb.core, libusb_package; print('OK pyusb', usb.__version__); print('backend', libusb_package.get_libusb1_backend())" >> %LOG% 2>&1

echo --- baixando Zadig (GitHub pbatard/libwdi, ultima versao) --- >> %LOG%
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol='Tls12'; $r=Invoke-RestMethod 'https://api.github.com/repos/pbatard/libwdi/releases/latest'; $a=$r.assets | Where-Object { $_.name -like 'zadig*.exe' } | Select-Object -First 1; 'release: '+$r.tag_name; 'url: '+$a.browser_download_url; Invoke-WebRequest $a.browser_download_url -OutFile (Join-Path '%~dp0' 'zadig.exe'); $f=Join-Path '%~dp0' 'zadig.exe'; 'sha256: '+(Get-FileHash $f).Hash; $s=Get-AuthenticodeSignature $f; 'assinatura: '+$s.Status+' | '+$s.SignerCertificate.Subject" >> %LOG% 2>&1

:fim
echo === fim === >> %LOG%
endlocal
