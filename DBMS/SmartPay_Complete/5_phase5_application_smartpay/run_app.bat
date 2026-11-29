@echo off
rem SmartPay: starts the web application
cd /d "%~dp0"
if not exist .venv\Scripts\activate.bat (
  echo Run setup_windows.bat first.
  pause
  exit /b 1
)
if not exist .env (
  echo The file .env is missing. Copy .env.example to .env and edit it.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
echo.
echo Open http://127.0.0.1:5000 in your browser. Press Ctrl+C to stop the server.
python app.py
pause
