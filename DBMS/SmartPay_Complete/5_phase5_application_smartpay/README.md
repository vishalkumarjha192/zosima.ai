# SmartPay – Payroll & Attendance Management System

A DBMS capstone project for a mid-sized IT company. One centralized **MySQL 8.0** database (7 tables, 22 stored
routines, 12 triggers) is used by a **Flask** web application with two roles: **HR/Admin** (full access) and
**Employee** (own records only).

## 1. Features

| Area | HR / Admin | Employee |
|---|---|---|
| Sign-in | Secure login/logout, hashed passwords, session timeout, lock after 5 failed attempts | same |
| People | Employee CRUD (delete = deactivate), departments, sign-in accounts, password reset/unlock | Own profile (read only) |
| Attendance | Add/edit records, filter by date/employee/status | Own history and summary |
| Leave | Approve / reject (quota, overlap and self-approval rules) | Apply, view status, cancel pending |
| Salary | Salary structures with full revision history | – |
| Payroll | Generate monthly payroll (atomic), mark as paid, payslips | Own payslips and payment history |
| Reports | 8 reports (attendance, late marks, salary expenditure, payroll summary, leave, attendance %, absences) + CSV export | – |
| UI | Bootstrap 5, sidebar navigation, dashboard cards and charts, search/filter, form validation, flash messages | same |

## 2. Architecture

```mermaid
flowchart LR
    B[Browser<br/>HTML5, CSS3, Bootstrap 5, JavaScript] -->|HTTP + session cookie + CSRF token| F
    subgraph F[Flask application]
      A[auth blueprint<br/>login, logout, password]
      H[hr blueprint<br/>@hr_required]
      E[employee blueprint<br/>@login_required]
      D[db.py<br/>parameterized queries<br/>3 connection pools]
      A --> D
      H --> D
      E --> D
    end
    D -->|smartpay_auth<br/>2 login procedures| M
    D -->|smartpay_hr<br/>reports, CRUD, 3 write procedures| M
    D -->|smartpay_emp<br/>8 self-service procedures only| M
    subgraph M[MySQL 8.0 database: smartpay]
      T[(7 tables + indexes)]
      P[Procedures and functions]
      R[Triggers and CHECK constraints]
    end
```

Rules are enforced in three layers: the **UI** (menus and HTML validation, convenience only), **Flask** (session, role
and ownership checks, server-side validation) and **MySQL** (least-privilege accounts, triggers, constraints,
transactions). If one layer has a bug, the next one still protects the data.

## 3. Folder structure

```
smartpay/
├── app.py                  application factory, error pages, security headers
├── config.py               settings from environment variables
├── db.py                   database layer: pools, parameterized queries, transactions
├── requirements.txt
├── .env.example            copy to .env
├── pytest.ini
├── database/               the five phases of SQL (run install_all.sql)
│   ├── install_all.sql  schema.sql  functions.sql  procedures.sql  triggers.sql
│   ├── sample_data.sql  indexes.sql  security.sql
│   └── reports.sql  transactions.sql    (reference / demo scripts, not needed to run the app)
├── routes/                 auth.py  hr.py  employee.py
├── utils/                  decorators.py  errors.py  validators.py  reports.py
├── templates/              base.html, login.html, hr/*, employee/*, shared/slip.html
├── static/                 css/style.css, js/app.js
├── tests/                  conftest.py, test_app.py
└── docs/                   test_results.txt, screenshots/
```

## 4. Requirements

* Python 3.10 or newer
* **MySQL 8.0.16 or newer** (CHECK constraints are enforced from 8.0.16; recursive CTEs and roles need 8.0)
* A browser with internet access (Bootstrap, Bootstrap Icons and Chart.js load from the jsDelivr CDN)
* Python packages: see `requirements.txt` (Flask, Flask-WTF, mysql-connector-python, python-dotenv)

## 5. Installation

Open the folder that contains `app.py` (it also contains `requirements.txt`, `database` and `templates`).

### Windows (Command Prompt, `cmd`)

Easiest: double-click `setup_windows.bat`, then `install_database.bat`, edit `.env` in Notepad, then `run_app.bat`.

The same steps by hand (type each line separately; **do not** use `source` or `cp`, they do not exist on Windows):

```bat
cd /d C:\path\to\the\folder\with\app.py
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

Notes for Windows:
* In **PowerShell** the `<` redirection does not work. Use Command Prompt, or run `cmd /c "mysql -u root -p < install_all.sql"`.
* If `mysql` is not recognised, use the full path, for example
  `"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p < install_all.sql`, or add the MySQL `bin` folder to PATH.
* If you keep the project inside OneDrive, creating `.venv` there can be slow; it is better to keep the project in a folder outside OneDrive.
* In PowerShell the virtual environment is activated with `.venv\Scripts\Activate.ps1` (you may first need `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`).

### Linux and macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd database && mysql -u root -p < install_all.sql && cd ..
cp .env.example .env        # then edit .env: set SECRET_KEY and the three DB passwords
python app.py               # http://127.0.0.1:5000
```

## 6. Database setup instructions

1. Install MySQL 8.0.16+ and make sure you can log in as `root` (or another account that can create databases,
   users, roles and triggers).
2. From the `database/` folder run `mysql -u root -p < install_all.sql`. It runs, in order:
   `schema.sql` → `functions.sql` → `procedures.sql` → `triggers.sql` → `sample_data.sql` → `indexes.sql` → `security.sql`.
   Running a file out of order fails, because each one builds on the previous.
3. **Server clock:** `sample_data.sql` generates payroll for Aug–Oct 2026, and payroll can only be generated for
   months that have ended, so the clock must be after 31 Oct 2026. On an older clock, load `schema.sql`,
   `functions.sql`, `procedures.sql`, `triggers.sql`, `indexes.sql` and `security.sql` only, and add your own data.
4. `security.sql` creates the three application accounts. **Change their passwords** in that file before loading it
   (and use the same values in `.env`):

   | MySQL account | Used for | Can do |
   |---|---|---|
   | `smartpay_auth` | sign-in | run the two `auth_*` procedures |
   | `smartpay_hr` | HR/Admin portal | read all, manage people/attendance/departments, run `Generate_Payroll`, `Approve_Leave`, `Update_Salary` |
   | `smartpay_emp` | employee self-service | run the eight `emp_*` procedures only (no table access) |

5. To reset everything: `DROP DATABASE smartpay;` and run `install_all.sql` again.

### Demo logins (from `sample_data.sql`)

| Username | Password | Role |
|---|---|---|
| `neha.sharma` | `Admin@123` | HR/Admin |
| `rahul.verma` | `Admin@123` | HR/Admin |
| `priya.nair`, `rohan.mehta`, `sneha.iyer`, … (`first.last`) | `Employee@123` | Employee |

Change or disable these accounts before real use.

## 7. Configuration (`.env`)

| Variable | Meaning |
|---|---|
| `SECRET_KEY` | long random string that signs the session cookie (required for stable sessions) |
| `SESSION_MINUTES` | idle timeout, default 30 |
| `SESSION_COOKIE_SECURE` | set to `1` when served over HTTPS |
| `DB_HOST`, `DB_PORT`, `DB_NAME` | database location (or `DB_SOCKET` for a local socket) |
| `DB_AUTH_*`, `DB_HR_*`, `DB_EMP_*` | user and password of the three accounts |

## 8. Security design

* **Passwords:** salted hashes (Werkzeug; PBKDF2-SHA256 for the sample users, scrypt for new ones). MySQL never sees a
  plain-text password.
* **Sessions:** HttpOnly + SameSite=Lax cookie, new session on login (no fixation), idle timeout, POST-only logout,
  `Cache-Control: no-store` on signed-in pages.
* **CSRF:** every form carries a token; every POST without a valid token is refused.
* **SQL injection:** every value is a bound parameter; the SQL text never contains user input. Searches escape LIKE wildcards.
* **RBAC on every route:** each protected view is wrapped in `@hr_required` or `@login_required`. Tests prove that anonymous
  users are redirected and employees get 403 on every HR route.
* **Ownership:** employee pages call self-service stored procedures that take no employee id; the user comes from the
  signed-in session only. Changing URLs or request parameters cannot reach another person's data.
* **Least privilege in MySQL:** three accounts; HR cannot read password hashes, edit salary rows or payroll amounts
  directly, or delete employees.
* **Safe errors:** friendly messages only; SQL errors, stack traces and passwords are never shown.
* **Login attempts:** 5 failures lock the account until HR unlocks it. (This also means someone could lock a known
  username on purpose; see future scope for IP-based throttling.)

## 9. Tests and results

```bash
pip install pytest
pytest              # needs the database; creates and removes its own test rows
```

The tests need DBA credentials only to create/remove fixtures (`TEST_DB_ROOT_USER`, `TEST_DB_ROOT_PASSWORD`; default
`root` without a password). **Run them on a development copy, not on a live database.**

**Result of my run (2026-11-24, MySQL 8.0.46, Python 3.12.3, Flask 3.1.3, mysql-connector-python 26.10.0): 55 passed, 0 failed.**
Running the suite twice gave the same result, and the last test confirms the row counts of all tables are unchanged.

| Area | Tests |
|---|---|
| Authentication and sessions (login, lockout, logout, cookies, CSRF, SQL injection, password change) | 14 |
| RBAC on every route | 5 |
| Ownership: employees cannot reach other people's data | 5 |
| HR: employees and departments | 7 |
| HR: attendance | 3 |
| Leave workflow | 5 |
| Salary structures | 3 |
| Payroll | 4 |
| Reports | 5 |
| Pages, headers, error pages, XSS escaping | 3 |
| Final check: database unchanged | 1 |

The full list is in `docs/test_results.txt`. Not covered: browser rendering (no automated browser test), load and
concurrency testing, and the CDN assets.

## 10. Screenshots

Screenshots are not included because they must come from your own running copy. `docs/screenshots/README.md` lists the
16 pages to capture and the file names to use.

## 11. Real-world use cases

* **Monthly payroll run:** HR checks attendance, runs one action, reviews the register, then marks payslips as paid after the bank transfer.
* **Leave management:** employees request leave from a phone; HR sees pending requests on the dashboard; quota and overlap rules are applied automatically.
* **Salary revisions and audits:** every revision keeps its history, and issued payslips never change, so past months can be explained.
* **Employee self-service:** staff view attendance, leave balance usage and payslips without asking HR, which cuts routine HR queries.
* **Management reporting:** department-wise salary cost, late-mark and absence patterns, and leave utilization, exportable to CSV for spreadsheets.

## 12. Future scope and scalability

* **Product features:** e-mail/SMS notifications and password reset by e-mail, biometric or geo-fenced check-in, holiday calendar table,
  leave balance carry-forward, multi-level approvals through the reporting manager, tax slabs in a table with declarations (old/new regime),
  bank advice file and payslip PDF e-mailing, audit-log table, two-factor sign-in, employee document uploads.
* **Security hardening:** IP-based rate limiting, Content-Security-Policy header with self-hosted assets, TLS to MySQL (`REQUIRE SSL`),
  a dedicated low-privilege MySQL definer for the stored routines, secret manager instead of `.env`.
* **Scalability:** run behind gunicorn/waitress and a reverse proxy with HTTPS; raise `DB_POOL_SIZE`; add MySQL read replicas for reports;
  partition `Attendance` by year and archive old years; cache dashboard queries; run payroll as a background job for very large companies;
  move to a REST API and a single-page front end if mobile apps are needed.

## 13. Known limitations

* Payroll treats an unrecorded weekday as loss of pay, so attendance must be complete before payroll.
* Income tax uses a simplified demonstration slab in `Calculate_Tax`, not a statutory calculator.
* Leave quota counts calendar days. Company holidays are stored as attendance rows of status `Holiday`.
* The app was tested with the pure-Python MySQL connector; the C extension should behave the same but was not available for testing.

## 14. Troubleshooting

| Problem | Fix |
|---|---|
| `Access denied for user 'smartpay_hr'` | `.env` passwords differ from those in `security.sql`, or `security.sql` was not run |
| `Access denied for user 'smartpay_hr'@'127.0.0.1'` (or `'::1'`) | MySQL does not map this connection to `localhost`. Create the same three accounts for that host: `CREATE USER 'smartpay_hr'@'127.0.0.1' IDENTIFIED BY '<same password>'; GRANT 'role_hr_admin' TO 'smartpay_hr'@'127.0.0.1'; SET DEFAULT ROLE ALL TO 'smartpay_hr'@'127.0.0.1';` and likewise for `smartpay_emp` / `role_employee` and `smartpay_auth` / `role_auth` |
| `'source' is not recognized` / `'cp' is not recognized` | You used Linux commands on Windows; use the Windows steps in section 5 |
| `can't open file 'app.py'` / `requirements.txt not found` | You are in the wrong folder: `cd` into the folder that contains `app.py` |
| `Payroll can be generated only after the month has ended` | the month is not finished (by design) |
| Sample data load stops at payroll | server clock is before 31 Oct 2026 (see section 6, step 3) |
| Pages look unstyled / charts missing | no internet access to the jsDelivr CDN |
| Sessions reset on every restart | `SECRET_KEY` is not set in `.env` |
