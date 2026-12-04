@echo off
chcp 65001 >nul
python -m pip install -r requirements.txt
python main.py
if errorlevel 1 (
  echo.
  echo Igra zakrylas s oshibkoj. Log: %APPDATA%\SunsetCoast\crash_log.txt
  echo Poprobuj bezopasnyj rezhim:  python main.py --safe
  pause
)
