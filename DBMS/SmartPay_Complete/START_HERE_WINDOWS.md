# START HERE (Windows)

## What went wrong in your first attempt

1. **The project was not in your folder.** `requirements.txt`, `app.py` and `database` were "not found" because this zip had not been extracted there.
   Extract the zip first (right-click, "Extract All"). The application is in the folder `5_phase5_application_smartpay`.
   You must `cd` into **that** folder (the one that contains `app.py`).
2. **Linux commands do not work in Windows.** `source`, `cp` and `&&` chains are for Linux/Mac. Use the Windows commands below.

## Easiest way: double-click three files

Open the folder `5_phase5_application_smartpay` and double-click, in this order:

1. `setup_windows.bat`      creates the virtual environment and installs the packages
2. `install_database.bat`   creates the database (asks for your MySQL **root** password)
3. open `.env` in Notepad and set `SECRET_KEY` (any long random text); leave the three database passwords as they are (they match `database\security.sql`)
4. `run_app.bat`            starts the website: open http://127.0.0.1:5000

Sign in as `neha.sharma` / `Admin@123` (HR/Admin) or `priya.nair` / `Employee@123` (employee).

## The same steps by hand (Command Prompt)

Type the lines one at a time. Replace the path in the first line with your own.

```bat
cd /d C:\Users\jhamj\OneDrive\Documents\collage-work\DBMS\SmartPay_Complete\5_phase5_application_smartpay
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cd database
mysql -u root -p --default-character-set=utf8mb4 < install_all.sql
cd ..
copy .env.example .env
notepad .env
python app.py
```

## Requirements before you start

* MySQL Server **8.0.16 or newer** installed and running (you need the root password).
* Python 3.10 or newer (when installing, tick "Add python.exe to PATH").
* Your computer clock must be after 31 October 2026 (the sample data creates payroll for August to October 2026).
* Internet access in the browser (Bootstrap and the charts load from a CDN).

## If something fails

| Message | Fix |
|---|---|
| `'mysql' is not recognized` | Use the full path: `"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p < install_all.sql`, or add that `bin` folder to PATH |
| `<` does not work / syntax error | You are in PowerShell. Use Command Prompt (`cmd`), or run `cmd /c "mysql -u root -p < install_all.sql"` |
| `Access denied for user 'smartpay_hr'` | The passwords in `.env` must match `database\security.sql`; run `install_database.bat` again |
| `Access denied ... @'127.0.0.1'` | See the Troubleshooting table in the application README (create the same three accounts for host 127.0.0.1) |
| `can't open file 'app.py'` | You are in the wrong folder; `cd` into the folder that contains `app.py` |
| Pages look unstyled | No internet access to the Bootstrap CDN |

Tip: if the project is inside OneDrive, creating `.venv` can be slow. Moving the whole folder outside OneDrive (for example `C:\SmartPay`) avoids this.

The `.bat` files were written for Windows but could not be run on Windows in my environment (I tested the application itself on Linux). If a `.bat` file misbehaves, use the manual steps above.
