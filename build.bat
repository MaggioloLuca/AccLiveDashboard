@echo off
cd /d "%~dp0"
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "ACC Live Dashboard" ^
  --icon "assets\icon.ico" --add-data "assets;assets" acc_dashboard.py
if errorlevel 1 (
  echo Build failed.
  pause
  exit /b 1
)
rem Keep an editable copy of the assets next to the exe: assets\icon.png there overrides the packed icon.
if not exist "dist\assets" mkdir "dist\assets"
copy /y "assets\icon.png" "dist\assets\icon.png" >nul
echo.
echo Done: dist\ACC Live Dashboard.exe  (recordings are saved in dist\recordings)
pause
