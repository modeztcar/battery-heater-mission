@echo off
setlocal
cd /d "%~dp0"
echo ESP32-C5 N8R4 only. Close Arduino Serial Monitor and the USB desktop app.
echo This writes firmware and partition table. It does not perform erase-flash.
set /p "JK_FLASH_PORT=COM port (example COM5): "
if not defined JK_FLASH_PORT exit /b 1
py -3 -m venv .flashenv
if errorlevel 1 goto fail
.flashenv\Scripts\python.exe -m pip install esptool==5.1.0
if errorlevel 1 goto fail
.flashenv\Scripts\python.exe -m esptool --chip esp32c5 --port "%JK_FLASH_PORT%" --baud 115200 --before default-reset --after hard-reset write-flash --flash-mode keep --flash-freq keep --flash-size keep 0x2000 bootloader.bin 0x8000 partitions.bin 0xe000 boot_app0.bin 0x10000 application.bin
if errorlevel 1 goto fail
echo Flash completed. Reset the board if needed.
pause
exit /b 0
:fail
echo Flash failed. Check Python, COM port, cable and BOOT mode.
pause
exit /b 1
