# SmartPay Phase 4: Test Report

**Environment:** MySQL 8.0.46 (Ubuntu 24.04), Python 3 with mysql-connector-python and Werkzeug. Database `smartpay` loaded from schema.sql, functions.sql, procedures.sql, triggers.sql, sample_data.sql, indexes.sql and security.sql.  
**Server date during the run:** 2026-11-20.  
**Accounts used:** `root` (DBA), `smartpay_hr`, `smartpay_emp`, `smartpay_auth`.  
**How to repeat:** `python3 run_tests.py` (runs every test, then `transactions.sql`, then the Python checks). Every test that changes data is rolled back or cleaned up, and TC-17 confirms the row counts are unchanged.

**Result: 60 of 60 tests passed.**

Error codes: `1644` is a SQLSTATE raised by SIGNAL in a trigger or procedure (the SQLSTATE is shown in brackets). `1142` / `1143` / `1370` are MySQL privilege errors. `1062` is a duplicate key. `3819` is a CHECK constraint violation.

| Test ID | Test | Input | Expected result | Actual result | Pass/Fail | Remarks |
|---|---|---|---|---|---|---|
| TC-01 | Valid employee insertion | HR account inserts EMP950 with all valid fields (rolled back afterwards) | Row inserted | 1 row inserted, employee_id=19 | PASS | Test data rolled back so the sample data stays unchanged. |
| TC-01b | Duplicate employee code / e-mail rejected | HR inserts a new employee with existing code EMP001 | Duplicate key error (1062) | ERROR 1062 (23000): Duplicate entry 'EMP001' for key 'Employee.uq_employee_code' | PASS | UNIQUE keys uq_employee_code / email / phone. |
| TC-01c | Invalid PAN format rejected | HR inserts employee with lowercase PAN abcde1234f | CHECK constraint error (3819) | ERROR 3819 (HY000): Check constraint 'chk_emp_pan' is violated. | PASS | Case-sensitive CHECK chk_emp_pan. |
| TC-02a | Negative salary via procedure | HR calls Update_Salary with basic_salary = -100 | Error 22003 | ERROR 1644 (22003): Salary components cannot be negative and basic salary must be greater than zero | PASS | Procedure validates before touching data. |
| TC-02b | Negative salary via direct INSERT | Direct INSERT with basic_salary = -1000 (as DBA) | Error 22003 from trigger | ERROR 1644 (22003): Salary components cannot be negative and basic salary must be greater than zero | PASS | Trigger trg_salary_prevent_negative_bi. |
| TC-02c | Boundary: basic salary exactly 0 | basic_salary = 0 | Rejected (basic must be > 0) | ERROR 1644 (22003): Salary components cannot be negative and basic salary must be greater than zero | PASS | Lower boundary. |
| TC-02d | Boundary: basic salary 0.01 accepted | basic_salary = 0.01 (closed historical period, rolled back) | Accepted | accepted, basic=0.01 | PASS | Smallest valid positive value. |
| TC-02e | Negative allowance rejected | hra = -1 | Error 22003 | ERROR 1644 (22003): Salary components cannot be negative and basic salary must be greater than zero | PASS | Applies to every salary component. |
| TC-03 | Duplicate attendance entry | HR inserts a second record for EMP004 on 2026-10-15 | Error 23000 (duplicate attendance) | ERROR 1644 (23000): Duplicate attendance: a record already exists for this employee and date | PASS | Trigger message is user-friendly; UNIQUE key is the backup. |
| TC-03b | Same employee, different date accepted | EMP004 on Saturday 2026-08-01 (no record yet) | Accepted | accepted | PASS | Valid control case. |
| TC-04 | Overlapping leave request | EMP004 applies 24-26 Dec (her pending leave is 21-31 Dec) | Error 45000 (overlap) | ERROR 1644 (45000): Leave dates overlap with an existing pending or approved leave | PASS | Trigger trg_leave_reject_overlap_bi. |
| TC-04b | Boundary: leave ends the day before existing leave | 20 Dec only (existing leave starts 21 Dec) | Accepted | accepted, leave_id>0=1 | PASS | Adjacent dates do not overlap. |
| TC-04c | Boundary: leave starts the day after existing leave | 1 Jan 2027 (existing leave ends 31 Dec) | Accepted | accepted, leave_id>0=1 | PASS | Adjacent dates do not overlap. |
| TC-04d | Boundary: leave starts on existing end date | 31 Dec - 2 Jan (existing leave ends 31 Dec) | Error 45000 (overlap) | ERROR 1644 (45000): Leave dates overlap with an existing pending or approved leave | PASS | One shared day is enough to overlap. |
| TC-04e | Boundary: leave starting 8 days in the past | Sick leave starting 8 days ago | Error 45000 (more than 7 days in the past) | ERROR 1644 (45000): Leave cannot start more than 7 days in the past | PASS | Limit enforced in emp_apply_leave. |
| TC-04f | Boundary: leave starting exactly 7 days in the past | Sick leave starting 7 days ago | Accepted | accepted | PASS | Upper edge of the allowed back-dating window. |
| TC-05 | Check-out before check-in | check-in 10:00, check-out 09:00 | Error 22007 | ERROR 1644 (22007): Check-out time must be later than check-in time | PASS | Trigger trg_attendance_validate_times_bi. |
| TC-05b | Boundary: check-out equal to check-in | check-in = check-out = 09:00 | Error 22007 | ERROR 1644 (22007): Check-out time must be later than check-in time | PASS | Must be strictly later. |
| TC-05c | Boundary: check-out one minute after check-in | 09:00 to 09:01 | Accepted | accepted | PASS | Smallest valid span. |
| TC-05d | Check-out without check-in | check-in NULL, check-out 18:00 | Error 22007 | ERROR 1644 (22007): Check-out requires a check-in time | PASS | A leaving time needs an arrival time. |
| TC-05e | Attendance for a future date | Present on 2026-12-30 (future) | Error 45000 | ERROR 1644 (45000): Attendance cannot be marked for a future date | PASS | Only On Leave / Holiday may be future-dated. |
| TC-06 | Duplicate monthly payroll (direct insert) | Copy of EMP001's September 2026 payroll row inserted again | Duplicate key error 1062 | ERROR 1062 (23000): Duplicate entry '1-2026-9' for key 'Payroll.uq_payroll_emp_period' | PASS | UNIQUE (employee_id, pay_year, pay_month). |
| TC-06b | Re-running payroll creates no duplicates | HR runs Generate_Payroll for September 2026 again | created=0, skipped=12 | created=0, skipped=12 | PASS | Procedure skips existing rows. |
| TC-06c | Boundary: payroll month 13 | month = 13 | Error 22003 | ERROR 1644 (22003): Invalid month or year | PASS | Valid months are 1 to 12. |
| TC-06d | Boundary: payroll month 0 | month = 0 | Error 22003 | ERROR 1644 (22003): Invalid month or year | PASS | Lower boundary. |
| TC-06e | Payroll for an unfinished month | November 2026 (current month) | Error 45000 | ERROR 1644 (45000): Payroll can be generated only after the month has ended | PASS | Month must have ended. |
| TC-06f | Deductions larger than gross | gross 1000, tax 900, PF 500 | Error 22003 | ERROR 1644 (22003): Total deductions cannot exceed gross salary | PASS | Trigger trg_payroll_validate_bi runs before the unique key. |
| TC-06g | Paid payroll cannot be edited | Raise gross of a Paid row (as DBA) | Error 45000 | ERROR 1644 (45000): Paid payroll records cannot be modified | PASS | Trigger trg_payroll_validate_bu. |
| TC-07a | Employee reads Employee table directly | smartpay_emp runs SELECT * FROM Employee | Error 1142 (denied) | ERROR 1142 (42000): SELECT command denied to user 'smartpay_emp'@'localhost' for table 'Employee' | PASS | Employee role has no table privileges. |
| TC-07b | Employee reads Payroll table directly | smartpay_emp runs SELECT * FROM Payroll | Error 1142 (denied) | ERROR 1142 (42000): SELECT command denied to user 'smartpay_emp'@'localhost' for table 'Payroll' | PASS |  |
| TC-07c | Employee reads login hashes | smartpay_emp reads User_Login | Error 1142 (denied) | ERROR 1142 (42000): SELECT command denied to user 'smartpay_emp'@'localhost' for table 'User_Login' | PASS |  |
| TC-07d | Employee runs Generate_Payroll | smartpay_emp calls Generate_Payroll | Error 1370 (execute denied) | ERROR 1370 (42000): execute command denied to user 'smartpay_emp'@'localhost' for routine 'smartpay.Generate_Payroll' | PASS |  |
| TC-07e | Employee runs Approve_Leave | smartpay_emp calls Approve_Leave | Error 1370 (execute denied) | ERROR 1370 (42000): execute command denied to user 'smartpay_emp'@'localhost' for routine 'smartpay.Approve_Leave' | PASS |  |
| TC-07f | Employee sees only own salary slips | emp_get_salary_slips for EMP004's login | 3 rows, all EMP004 | 3 rows, employee codes: ['EMP004'] | PASS | The procedure has no employee_id parameter. |
| TC-07g | Employee sees only own attendance | Attendance of EMP004's login for Sept 2026 | 22 rows, all EMP004 | 22 rows, employee codes: ['EMP004'] | PASS |  |
| TC-07h | Unknown user id returns nothing | emp_get_profile for non-existent user 9999 | 0 rows | 0 rows returned | PASS | No data leak for invalid ids. |
| TC-07i | Employee cancels someone else's leave | EMP005's login cancels EMP004's pending leave 14 | Error 45000 | ERROR 1644 (45000): Only your own pending leave requests can be cancelled | PASS | Ownership checked in SQL. |
| TC-08a | Employee updates a salary row | smartpay_emp runs UPDATE Salary | Error 1142 (denied) | ERROR 1142 (42000): UPDATE command denied to user 'smartpay_emp'@'localhost' for table 'Salary' | PASS |  |
| TC-08b | Employee inserts a salary row | smartpay_emp runs INSERT INTO Salary | Error 1142 (denied) | ERROR 1142 (42000): INSERT command denied to user 'smartpay_emp'@'localhost' for table 'Salary' | PASS |  |
| TC-08c | Employee calls Update_Salary | smartpay_emp calls Update_Salary | Error 1370 (execute denied) | ERROR 1370 (42000): execute command denied to user 'smartpay_emp'@'localhost' for routine 'smartpay.Update_Salary' | PASS |  |
| TC-08d | HR edits Salary directly (bypassing the procedure) | smartpay_hr runs UPDATE Salary | Error 1142 (denied) | ERROR 1142 (42000): UPDATE command denied to user 'smartpay_hr'@'localhost' for table 'Salary' | PASS | HR must use Update_Salary. |
| TC-08e | Employee id passed as 'HR' caller | Update_Salary with caller user_id 5 (an EMPLOYEE login) | Error 28000 | ERROR 1644 (28000): Only an active HR_ADMIN user can change salary structures | PASS | Role re-checked inside the procedure. |
| TC-08f | HR edits payroll amounts directly | smartpay_hr updates Payroll.gross_salary | Error 1143 (column denied) | ERROR 1143 (42000): UPDATE command denied to user 'smartpay_hr'@'localhost' for column 'gross_salary' in table 'Payroll' | PASS | Only payment columns are updatable. |
| TC-09 | Successful payroll transaction | Generate_Payroll for Oct 2026 with test employee EMP901 (valid salary) added | 1 payslip created, 12 skipped, COMMIT | created=1, skipped_existing=12; payslip row saved with status Generated | PASS | transactions.sql section 5; the procedure runs START TRANSACTION ... COMMIT. |
| TC-10 | Failed payroll transaction with rollback | Same run, but test employee EMP902 has no salary structure | Error 45000; no new payroll rows (all-or-nothing) | ERROR 1644 (45000): No salary structure in force for this employee and month; Oct rows 12 before and 12 after; rows for EMP901 = 0 | PASS | transactions.sql section 4; EXIT HANDLER issues ROLLBACK then RESIGNAL. |
| TC-11a | HR cannot read password hashes | smartpay_hr selects password_hash | Error 1143 (column denied) | ERROR 1143 (42000): SELECT command denied to user 'smartpay_hr'@'localhost' for column 'password_hash' in table 'User_Login' | PASS | Column-level privilege. |
| TC-11b | HR cannot delete employees | smartpay_hr runs DELETE on Employee | Error 1142 (denied) | ERROR 1142 (42000): DELETE command denied to user 'smartpay_hr'@'localhost' for table 'Employee' | PASS | Employees are deactivated instead. |
| TC-11c | Non-HR caller rejected by Approve_Leave | Approve_Leave with reviewer user_id 5 (EMPLOYEE) | Error 28000 | ERROR 1644 (28000): Only an active HR_ADMIN user can review leave requests | PASS |  |
| TC-11d | HR cannot approve own leave | Rahul (HR) approves his own pending leave 13 | Error 45000 | ERROR 1644 (45000): HR cannot review their own leave request | PASS | Separation of duties. |
| TC-11e | Plain-text password cannot be stored | password_hash = 'Employee@123' (not a hash) | CHECK error 3819 | ERROR 3819 (HY000): Check constraint 'chk_login_hash' is violated. | PASS | A real PBKDF2 hash is far longer than 60 characters. |
| TC-11f | Employee applies for leave and sees status | EMP005 applies Casual leave 14-15 Dec | Row created with status Pending | emp_get_leaves first row: 22; Casual; 2026-12-14; 2026-12-15; 2; Family event; Pending | PASS | emp_get_leaves lists it after commit. |
| TC-11g | Account lock after 5 failed logins, reset on success | 5 failed logins for user 12 | is_locked = 1 | is_locked = 1 | PASS | Flask refuses login while locked; HR can unlock. |
| TC-11h | Successful login resets the counter | One successful login | failed counter back to 0 | is_locked = 0 | PASS |  |
| TC-11i | Auth account cannot read tables | smartpay_auth runs SELECT on User_Login | Error 1142 (denied) | ERROR 1142 (42000): SELECT command denied to user 'smartpay_auth'@'localhost' for table 'User_Login' | PASS | Only the two auth_* procedures are allowed. |
| TC-12 | SAVEPOINT partial rollback | Insert 3 attendance days with savepoints, one duplicate, then ROLLBACK TO the first savepoint | Only the first day remains after COMMIT | before partial rollback: 05, 06, 07 Oct; after ROLLBACK TO sp_day1: 05 Oct; committed: 05 Oct | PASS | transactions.sql section 3. |
| TC-13 | ROLLBACK undoes an insert | Insert attendance, check row count, ROLLBACK | 1 row inside, 0 rows after | rows_inside_transaction = 1; rows_after_rollback = 0 | PASS | transactions.sql section 2. |
| TC-14 | Invalid 'mark as paid' is rolled back | UPDATE status to Paid without payment_date inside a transaction, then ROLLBACK | CHECK error 3819; status stays Generated | ERROR 3819 (HY000): Check constraint 'chk_pay_paid' is violated; status after failed update = Generated | PASS | transactions.sql section 6. |
| TC-15 | SQL injection attempts against the login lookup | Python mysql-connector, parameterized CALL auth_get_login(%s) with 5 attack strings: ' OR '1'='1 / x'; DROP TABLE Employee; -- / admin' --  ... | 0 rows for every attack string; real username returns 1 row; tables intact | rows returned for attack strings: 0, 0, 0, 0, 0; real username rows: 1; Employee rows after: 12 | PASS | Values are sent as bound parameters, never concatenated into SQL text. |
| TC-16 | Password hash verification | Stored hash of priya.nair checked with the right password, a wrong-case password and an injection string | True, False, False; hash is PBKDF2-SHA256 with salt, never plain text | True, False, False; stored value starts with 'pbkdf2:sha256:1000000$...' (103 characters) | PASS | Werkzeug generate_password_hash / check_password_hash. |
| TC-17 | Test run leaves data unchanged | Row counts of 6 tables before and after all tests | identical counts | before 12/17/780/36/14/12; after 12/17/780/36/14/12 | PASS | Employee/Salary/Attendance/Payroll/Leave_Request/User_Login. |

## Coverage of the required test list

| Required case | Test IDs |
|---|---|
| Valid employee insertion | TC-01 |
| Negative salary insertion | TC-02a, TC-02b, TC-02c (boundary 0), TC-02d (boundary 0.01), TC-02e |
| Duplicate attendance entry | TC-03, TC-03b |
| Overlapping leave request | TC-04, TC-04b to TC-04f |
| Invalid check-in / check-out time | TC-05, TC-05b to TC-05e |
| Duplicate monthly payroll | TC-06, TC-06b to TC-06g |
| Unauthorized employee access | TC-07a to TC-07i, TC-11a, TC-11i |
| Employee attempting salary modification | TC-08a to TC-08f |
| Successful payroll transaction | TC-09 |
| Failed payroll transaction with rollback | TC-10, TC-14 |
| SAVEPOINT / ROLLBACK / COMMIT | TC-12, TC-13, TC-09 |
| Password hashing and SQL injection | TC-11e, TC-15, TC-16 |

## Known limits (not covered by these tests)

- Employee ownership is enforced in the database by self-service procedures that derive the employee from `user_id`. The application must pass the `user_id` from the authenticated session (Phase 5 tests this through the web layer). MySQL has no row-level security, so this is the strongest per-person check short of one MySQL account per employee.
- Direct writes by the DBA account (`root`) bypass role grants by design. Triggers and CHECK constraints still apply.
- No performance or concurrency (parallel payroll runs) tests were run in this phase.
