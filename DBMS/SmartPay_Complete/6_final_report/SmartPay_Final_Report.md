# SmartPay – Payroll & Attendance Management System

A DBMS capstone project for a **mid-sized IT company**. One centralized **MySQL 8.0** database (7 tables, 18 stored procedures, 4 functions, 12 triggers) is used by a **Python Flask** web application with two roles: **HR/Admin** (full access) and **Employee** (own records only).

**Tech stack:** MySQL 8.0 · Python 3 · Flask · HTML5 · CSS3 · Bootstrap 5 · JavaScript · MySQL Connector

## Project details

| | |
|---|---|
| **Student** | Vishal Kumar Jha |
| **Roll number** | 2501730124 |
| **Programme** | B.Tech Computer Science and Engineering (AI and ML) |
| **Department / University** | Department of SOET, K.R Mangalam University |
| **Course** | Database Management Systems (Capstone) |
| **Project guide** | Megha Sharma |

---

## Table of contents

1. [Features](#features)
2. [Architecture](#architecture)
3. [Database design](#database-design)
4. [Project structure](#project-structure)
5. [Requirements](#requirements)
6. [Installation](#installation)
7. [Configuration](#configuration)
8. [Demo logins](#demo-logins)
9. [Reports](#reports)
10. [Security](#security)
11. [Performance (indexes)](#performance-indexes)
12. [Testing](#testing)
13. [Screenshots](#screenshots)
14. [Limitations](#limitations)
15. [Future scope](#future-scope)
16. [Troubleshooting](#troubleshooting)
17. [References](#references)

---

## Features

| Area | HR / Admin | Employee |
|---|---|---|
| Sign-in | Secure login and logout, hashed passwords, 30-minute idle timeout, account lock after 5 failed attempts | Same |
| People | Employee CRUD (delete means deactivate), departments, sign-in accounts, password reset and unlock | View own profile |
| Attendance | Add and edit daily records, filters, late flag | View own history and summary |
| Leave | Approve or reject (yearly quota, overlap and self-approval rules) | Apply, view status, cancel pending requests |
| Salary | Salary structures with full effective-dated history | – |
| Payroll | Atomic monthly generation, mark as paid, printable payslips | View own payslips and payment history |
| Reports | 8 SQL reports with CSV export | – |
| Interface | Responsive Bootstrap 5 layout, sidebar, dashboard cards and charts, search and filters, form validation, flash messages | Same |

## Architecture

SmartPay has three tiers. The browser shows pages, Flask handles sessions, roles and validation, and MySQL enforces the final rules with constraints, triggers, procedures and privileges.

```mermaid
flowchart LR
    B[Browser<br/>HTML5, CSS3, Bootstrap 5, JavaScript] -->|HTTP + session cookie + CSRF token| F
    subgraph F[Flask application]
      A[auth blueprint<br/>login, logout, password]
      H[hr blueprint<br/>HR_ADMIN only]
      E[employee blueprint<br/>signed-in users]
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

**Three layers of protection**

| Layer | What it enforces |
|---|---|
| Browser | HTML5 validation and role-based menus (convenience only) |
| Flask | Sign-in, role check on every route, ownership, server-side validation, CSRF, safe error messages |
| MySQL | Constraints, triggers, procedures, transactions, three least-privilege accounts |

## Database design

All phases use **one database** (`smartpay`). The seven tables are in third normal form (and BCNF).

```mermaid
erDiagram
    DEPARTMENT ||--o{ EMPLOYEE : employs
    EMPLOYEE |o--o| DEPARTMENT : heads
    EMPLOYEE |o--o{ EMPLOYEE : manages
    EMPLOYEE ||--o| USER_LOGIN : has_login
    EMPLOYEE ||--o{ ATTENDANCE : has
    EMPLOYEE ||--o{ LEAVE_REQUEST : applies
    EMPLOYEE ||--o{ SALARY : salary_history
    EMPLOYEE ||--o{ PAYROLL : is_paid
    SALARY ||--o{ PAYROLL : applied_in
    LEAVE_REQUEST |o--o{ ATTENDANCE : marks_on_leave
    USER_LOGIN |o--o{ LEAVE_REQUEST : reviews
    USER_LOGIN |o--o{ ATTENDANCE : records
    USER_LOGIN |o--o{ SALARY : creates
    USER_LOGIN ||--o{ PAYROLL : generates

    DEPARTMENT { int department_id PK
                 string department_name UK
                 int head_employee_id FK }
    EMPLOYEE { int employee_id PK
               string employee_code UK
               string email UK
               int department_id FK
               int manager_id FK }
    USER_LOGIN { int user_id PK
                 int employee_id FK
                 string username UK
                 string role }
    SALARY { int salary_id PK
             int employee_id FK
             date effective_from
             date effective_to }
    LEAVE_REQUEST { int leave_id PK
                    int employee_id FK
                    string status }
    ATTENDANCE { bigint attendance_id PK
                 int employee_id FK
                 date attendance_date }
    PAYROLL { int payroll_id PK
              int employee_id FK
              int salary_id FK
              int pay_year
              int pay_month }
```

This diagram shows only keys. The full column list is in `database/schema.sql`. The entity *Leave* is the table `Leave_Request`, because `LEAVE` is a reserved word in MySQL.

**What the database enforces by itself**

| Requirement | Mechanism |
|---|---|
| One attendance record per employee per day | `UNIQUE (employee_id, attendance_date)` plus a trigger with a readable message |
| One payroll row per employee per month | `UNIQUE (employee_id, pay_year, pay_month)`; `Generate_Payroll` also skips existing rows |
| Salary history | `effective_from` / `effective_to`; `Update_Salary` closes the old row; `UNIQUE (employee_id, is_current)` allows only one open row |
| No negative salary, valid times, deductions not above gross | CHECK constraints plus triggers |
| Overlapping leave rejected | Trigger on `Leave_Request` |
| People are never erased | Foreign keys with `ON DELETE RESTRICT`; employees are deactivated |

**Inventory (counted from the live database):** 7 tables · 14 foreign keys · 12 unique constraints · 31 CHECK constraints · 5 generated columns · 4 functions · 18 procedures · 12 triggers · 3 added indexes · 3 roles · 3 application accounts.

**Payroll rules (`Generate_Payroll`)**

* Working days = weekdays in the month minus days recorded as Holiday.
* Loss-of-pay days = working days − present − paid leave (minimum 0). A weekday with no record counts as loss of pay.
* Earned gross = monthly gross × (working days − LOP days) ÷ working days.
* Provident fund = the PF percentage (12% by default) of the earned basic salary.
* Income tax uses a **simplified demonstration slab model** (not a statutory calculator); professional tax is a flat 200.00.
* The whole run is **one transaction**: any error rolls everything back.

## Project structure

```
smartpay/
├── app.py                  application factory, error pages, security headers
├── config.py               settings from environment variables
├── db.py                   database layer: pools, parameterized queries, transactions
├── requirements.txt   .env.example   pytest.ini   README.md
├── setup_windows.bat   install_database.bat   run_app.bat   run_tests.bat
├── database/
│   ├── install_all.sql     installs everything in the right order
│   ├── schema.sql  functions.sql  procedures.sql  triggers.sql
│   ├── sample_data.sql  indexes.sql  security.sql
│   └── reports.sql  transactions.sql     (reference / demo scripts)
├── routes/                 auth.py   hr.py (23 routes)   employee.py (7 routes)
├── utils/                  decorators.py  errors.py  validators.py  reports.py
├── templates/              24 HTML templates (base, login, hr/, employee/, shared/)
├── static/                 css/style.css   js/app.js
├── tests/                  conftest.py   test_app.py (55 tests)
└── docs/                   test_results.txt   screenshots/
```

## Requirements

* **Python 3.10 or newer**
* **MySQL Server 8.0.16 or newer** (CHECK constraints are enforced from 8.0.16; the project was built and tested on MySQL 8.0.46). Use real MySQL, not MariaDB.
* A browser with internet access (Bootstrap, Bootstrap Icons and Chart.js load from the jsDelivr CDN)
* The server clock must be **after 31 October 2026**, because the sample data generates payroll for August to October 2026.

Python packages (`requirements.txt`): Flask, Flask-WTF, mysql-connector-python, python-dotenv.

Versions used for development and testing: Ubuntu 24.04, MySQL 8.0.46, Python 3.12.3, Flask 3.1.3, Werkzeug 3.1.9, Flask-WTF 1.3.0, mysql-connector-python 26.10.0, python-dotenv 1.2.4, Jinja2 3.1.6, pytest 9.2.0, Bootstrap 5.3.3, Chart.js 4.4.3.

## Installation

Open the folder that contains `app.py`.

### Windows (Command Prompt)

Easiest: double-click `setup_windows.bat`, then `install_database.bat`, edit `.env` in Notepad, then double-click `run_app.bat`.

The same steps by hand (type each line separately):

```bat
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

* In **PowerShell** the `<` redirection does not work; use Command Prompt (`cmd`).
* If `mysql` is not recognised, add `C:\Program Files\MySQL\MySQL Server 8.0\bin` to your PATH, or use the full path to `mysql.exe`.

### Linux and macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd database && mysql -u root -p < install_all.sql && cd ..
cp .env.example .env        # then edit .env
python app.py
```

Open **http://127.0.0.1:5000**.

To start over: `DROP DATABASE smartpay;` and run `install_all.sql` again.

## Configuration

Copy `.env.example` to `.env` (never commit `.env`).

| Variable | Meaning |
|---|---|
| `SECRET_KEY` | Long random string that signs the session cookie |
| `SESSION_MINUTES` | Idle timeout (default 30) |
| `SESSION_COOKIE_SECURE` | Set to `1` when served over HTTPS |
| `DB_HOST`, `DB_PORT`, `DB_NAME` | Database location (`DB_SOCKET` can replace host and port on Linux/macOS) |
| `DB_AUTH_*`, `DB_HR_*`, `DB_EMP_*` | User and password of the three MySQL accounts created by `database/security.sql` |

The three MySQL accounts and what they can do:

| Account | Role | Used for | Can do |
|---|---|---|---|
| `smartpay_auth` | `role_auth` | Sign-in | Run the two login procedures only |
| `smartpay_hr` | `role_hr_admin` | HR/Admin portal | Read business tables (never password hashes); manage employees, departments and attendance; run `Generate_Payroll`, `Approve_Leave`, `Update_Salary` |
| `smartpay_emp` | `role_employee` | Employee self-service | Run eight self-service procedures only; no table access |

The passwords in `security.sql` and `.env.example` are **demo values: change them before any real use** (in both places).

## Demo logins

From `sample_data.sql` (3 departments, 12 employees, 780 attendance rows, 36 payroll rows):

| Username | Password | Role |
|---|---|---|
| `neha.sharma` | `Admin@123` | HR/Admin |
| `rahul.verma` | `Admin@123` | HR/Admin |
| `priya.nair`, `rohan.mehta`, `sneha.iyer`, … (`first.last`) | `Employee@123` | Employee |

## Reports

Available to HR/Admin in the web application, with CSV export.

| No. | Report | SQL techniques |
|---|---|---|
| 1 | Monthly attendance summary | LEFT JOIN, GROUP BY, conditional SUM, stored function |
| 2 | Individual salary slip | 4-table JOIN, date functions, masked bank account |
| 3 | Late-marks report | JOIN, GROUP BY, HAVING, correlated subquery |
| 4 | Department-wise salary expenditure | GROUP BY WITH ROLLUP, GROUPING(), subquery |
| 5 | Monthly payroll summary | Conditional SUM, window function `LAG()` |
| 6 | Leave utilization | JOIN, conditional SUM, HAVING |
| 7 | Attendance percentage with department rank | Derived table, `RANK() OVER (PARTITION BY ...)` |
| 8 | Employees with excessive absences | GROUP BY employee and month, HAVING, nested subquery |

## Security

| Threat | Control |
|---|---|
| Weak or stolen passwords | Salted hashes (PBKDF2-SHA256 for sample users, scrypt for new passwords); lock after 5 failed attempts; same message for wrong password and unknown user |
| SQL injection | Every value is a bound parameter; no routine builds SQL from text; LIKE wildcards are escaped |
| Employee reading another employee's data | Self-service procedures with **no employee_id parameter** (the employee comes from the signed-in session); the employee account has no table privileges |
| Employee changing salary or payroll | No INSERT, UPDATE or EXECUTE rights; HR also cannot edit salary rows or payroll amounts directly |
| CSRF | Token in every form; POST without a valid token is refused |
| Session theft or fixation | HttpOnly and SameSite=Lax cookie, new session on login, idle timeout, POST-only logout |
| Information leakage | Friendly messages only; no stack traces or SQL errors shown |
| XSS | Jinja2 escapes all output |

**Trust boundary:** the employee connection is shared, so the application must pass the user id from the session. MySQL has no row-level security.

## Performance (indexes)

The sample database is too small to show index effects, so a throw-away copy with 400 employees, 191,200 attendance rows, 8,800 payroll rows and 2,400 leave requests was used (`EXPLAIN ANALYZE`, median of 5 runs).

```sql
CREATE INDEX idx_attendance_date_cover ON Attendance (attendance_date, employee_id, status, is_late);
CREATE INDEX idx_payroll_period        ON Payroll (pay_year, pay_month);
CREATE INDEX idx_leave_status_start    ON Leave_Request (status, start_date);
```

| Query | Before | After | Change |
|---|---|---|---|
| Monthly attendance report (1 month) | 237.0 ms | 10.0 ms | **23.7× faster** |
| Late marks (3 months) | 68.3 ms | 11.9 ms | 5.7× faster |
| Absences (3 months) | 86.2 ms | 14.5 ms | 5.9× faster |
| Payroll register (1 month) | 2.71 ms | 0.50 ms | 5.4× faster |
| Pending leave list | 1.46 ms | 0.91 ms | 1.6× faster |

Reports 4 and 5 gained nothing from the payroll index, so no index was added for them. Timings were measured in a sandbox and are meaningful as comparisons, not as absolute speeds.

## Testing

| Level | Result |
|---|---|
| 11 schema constraint checks (Phase 1) | All behaved as designed |
| 60 database-level tests under the real `smartpay_hr`, `smartpay_emp` and `smartpay_auth` accounts (Phase 4) | **60 passed, 0 failed** |
| 55 application tests through the Flask test client against the real database (Phase 5) | **55 passed, 0 failed** |
| Live server check with `curl` (login, dashboards, report, CSV export, logout, employee refused on an HR page) | As expected |

The 55 application tests cover: sign-in and sessions (including 5 SQL-injection login strings and CSRF), RBAC on all 33 protected routes (an employee gets 403 on all 23 HR routes), ownership (tampered `employee_id` / `user_id` parameters), employee, department, attendance, leave, salary and payroll workflows, all report pages and CSV export, security headers and HTML escaping. The last test confirms the row counts of all tables are unchanged.

Run them on a **development** database (they create and remove their own rows and need DBA credentials):

```bat
pip install pytest
set TEST_DB_ROOT_USER=root
set TEST_DB_ROOT_PASSWORD=your_root_password
python -m pytest
```

(Linux/macOS: `export TEST_DB_ROOT_PASSWORD=...` instead of `set`.) The full list of results is in `docs/test_results.txt`.

**Not covered:** browser rendering (no automated browser test), load and concurrency testing, and the CDN files.

## Screenshots

Add your screenshots to `docs/screenshots/` and link them here, for example `![HR dashboard](docs/screenshots/02-hr-dashboard.png)`. The main pages to capture: login, HR dashboard, employee list, add employee, attendance, leave approval, salary history, payroll register, salary slip, a report, employee dashboard, employee leave, employee slips, and the 403 page.

## Limitations

* Income tax uses a simplified demonstration model, not a statutory calculator.
* A weekday with no attendance record counts as loss of pay, so attendance must be complete before running payroll.
* The leave quota counts calendar days; company holidays are stored as attendance rows with status `Holiday`.
* Locking an account after 5 failed sign-ins can be misused to lock a known username on purpose.
* Employee ownership relies on the application passing the signed-in user's id (MySQL has no row-level security).
* The stored routines run with the `root` definer in this project; use a dedicated low-privilege definer in production.
* Tested with the pure-Python MySQL connector on Linux; the `.bat` helper scripts were not run on Windows by the author of the tests.

## Future scope

* **Features:** e-mail/SMS notifications and password reset by e-mail, biometric or geo-fenced check-in, holiday calendar table, leave carry-forward, multi-level approvals, tax slabs in a table with declarations, payslip PDFs by e-mail, audit-log table, two-factor sign-in.
* **Security:** IP-based rate limiting, Content-Security-Policy with self-hosted assets, TLS to MySQL, secrets manager, low-privilege definer for the routines.
* **Scalability:** gunicorn or waitress behind a reverse proxy with HTTPS, larger connection pool, read replicas for reports, partitioning and archiving `Attendance` by year, cached dashboards, payroll as a background job, REST API and a single-page or mobile front end.

## Troubleshooting

| Problem | Fix |
|---|---|
| `'mysql' is not recognized` (Windows) | Add the MySQL `bin` folder to PATH, or use the full path to `mysql.exe` |
| `<` gives a syntax error (Windows) | You are in PowerShell; use Command Prompt |
| `Access denied for user 'smartpay_...'` | The passwords in `.env` must match those in `database/security.sql`, and `security.sql` must have run (check with `SELECT user FROM mysql.user WHERE user LIKE 'smartpay%';`) |
| `Access denied ... @'127.0.0.1'` | Create the same three accounts for host `127.0.0.1` (see the `CREATE USER` / `GRANT` / `SET DEFAULT ROLE` lines in `security.sql`) |
| `Payroll can be generated only after the month has ended` | By design: payroll is only generated for finished months |
| Sample-data load stops at payroll | The server clock is before 31 Oct 2026 |
| Pages look unstyled or charts are missing | No internet access to the jsDelivr CDN |
| Sessions reset on every restart | `SECRET_KEY` is not set in `.env` |
| `can't open file 'app.py'` | You are in the wrong folder |

## References

1. Elmasri, R. and Navathe, S. B., *Fundamentals of Database Systems*, 7th ed., Pearson, 2016.
2. Silberschatz, A., Korth, H. F. and Sudarshan, S., *Database System Concepts*, 7th ed., McGraw-Hill, 2019.
3. Date, C. J., *An Introduction to Database Systems*, 8th ed., Pearson, 2003.
4. Codd, E. F., A Relational Model of Data for Large Shared Data Banks, *Communications of the ACM*, 13(6), 1970.
5. Oracle, *MySQL 8.0 Reference Manual*, https://dev.mysql.com/doc/refman/8.0/en/
6. Oracle, *MySQL Connector/Python Developer Guide*, https://dev.mysql.com/doc/connector-python/en/
7. Pallets Projects, *Flask*, *Werkzeug* and *Jinja* documentation, https://palletsprojects.com/
8. *Flask-WTF Documentation*, https://flask-wtf.readthedocs.io/
9. OWASP Cheat Sheet Series (SQL Injection Prevention, Password Storage, CSRF Prevention, Session Management), https://cheatsheetseries.owasp.org/
10. *Bootstrap 5.3*, https://getbootstrap.com/docs/5.3/ · *Chart.js*, https://www.chartjs.org/docs/ · *Mermaid*, https://mermaid.js.org/ · *pytest*, https://docs.pytest.org/

## License

This is an academic project.