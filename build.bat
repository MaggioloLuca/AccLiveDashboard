@echo off
cd /d "%~dp0"
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "ACC Live Dashboard" ^
  --icon "assets\icon.ico" --add-data "assets;assets" acc_dashboard.py
if errorlevel 1 (
  echo Build failed.
  pause
  exit /b 1
)
rem Keep an editable copy of the assets next to the exe: assets\icon.png or icon.ico there overrides the packed icon.
xcopy /y /e /i "assets" "dist\assets" >nul
echo.
echo Done: dist\ACC Live Dashboard.exe  (recordings are saved in dist\recordings;
echo settings.ini is created next to the exe on first run)
pause
