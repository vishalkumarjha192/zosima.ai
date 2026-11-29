@echo off
rem SmartPay: runs the 55 automated tests. Use a DEVELOPMENT database only: the tests create and remove their own rows.
cd /d "%~dp0"
call .venv\Scripts\activate.bat
pip install pytest
set TEST_DB_ROOT_USER=root
set /p TEST_DB_ROOT_PASSWORD=MySQL root password: 
python -m pytest
pause
