@echo off
rem SmartPay: creates the whole database (tables, routines, triggers, sample data, indexes, accounts)
cd /d "%~dp0database"
set "MYSQL=mysql"
where mysql >nul 2>nul
if errorlevel 1 (
  if exist "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" (
    set "MYSQL=C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
  ) else (
    echo mysql.exe was not found. Add the MySQL "bin" folder to your PATH, or edit this file.
    pause
    exit /b 1
  )
)
echo You will be asked for the MySQL root password.
"%MYSQL%" -u root -p --default-character-set=utf8mb4 < install_all.sql
if errorlevel 1 (
  echo.
  echo FAILED. Read the error message above.
  pause
  exit /b 1
)
echo.
echo Database installed. Now make sure .env has the same passwords as database\security.sql, then run run_app.bat
pause
