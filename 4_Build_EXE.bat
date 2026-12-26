@echo off
cd /d "%~dp0"
python -m PyInstaller --noconfirm SCEWS.spec
if errorlevel 1 exit /b 1
echo Built dist\SCEWS.exe and dist\SCEWS-v0.13.1\SCEWS-Portable.exe

