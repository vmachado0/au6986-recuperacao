@echo off
cd /d "%~dp0"
set LOG="%~dp0instalar_log.txt"
echo === instalar offline (%date% %time%) === > %LOG%
"%~dp0venv\Scripts\python.exe" -m pip install --disable-pip-version-check --no-index --find-links "%~dp0wheels" pyusb libusb-package >> %LOG% 2>&1
"%~dp0venv\Scripts\python.exe" -c "import usb.core, libusb_package; print('OK pyusb', usb.__version__); print('backend', libusb_package.get_libusb1_backend())" >> %LOG% 2>&1
echo === fim === >> %LOG%
