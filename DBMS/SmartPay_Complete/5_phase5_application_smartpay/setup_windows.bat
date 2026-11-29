@echo off
rem SmartPay: one-time setup on Windows (creates a virtual environment and installs the packages)
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.10 or newer from python.org and tick "Add python.exe to PATH".
  pause
  exit /b 1
)
if not exist .venv (
  python -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env (
  copy .env.example .env >nul
  echo.
  echo Created the file .env - open it in Notepad and set SECRET_KEY and the three database passwords.
)
echo.
echo Next steps: 1^) install_database.bat   2^) edit .env   3^) run_app.bat
pause
