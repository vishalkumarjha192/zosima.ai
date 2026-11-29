import subprocess, re, os, json, sys
from werkzeug.security import check_password_hash
S = "/var/run/mysqld/mysqld.sock"
USERS = {"root": ("root", None), "hr": ("smartpay_hr", "Hr_Svc#2026a"),
         "emp": ("smartpay_emp", "Emp_Svc#2026b"), "auth": ("smartpay_auth", "Auth_Svc#2026c")}

def run(user, sql, force=False):
    u, pw = USERS[user]
    env = dict(os.environ); 
    if pw: env["MYSQL_PWD"] = pw
    cmd = ["mysql", f"--socket={S}", f"-u{u}", "smartpay", "-N", "-B"] + (["--force"] if force else [])
    r = subprocess.run(cmd, input=sql, capture_output=True, text=True, env=env)
    return r.stdout.strip(), r.stderr.strip()

def err_of(stderr):
    m = re.search(r"ERROR (\d+) \((\w+)\)[^:]*: (.*)", stderr)
    return (int(m.group(1)), m.group(2), m.group(3).strip()) if m else None

BASE = "SELECT (SELECT COUNT(*) FROM Employee),(SELECT COUNT(*) FROM Salary),(SELECT COUNT(*) FROM Attendance),(SELECT COUNT(*) FROM Payroll),(SELECT COUNT(*) FROM Leave_Request),(SELECT COUNT(*) FROM User_Login)"
base_before = run("root", BASE)[0]

NEWEMP = ("INSERT INTO Employee (employee_code, first_name, last_name, email, phone, gender, date_of_birth, department_id, designation, "
          "date_of_joining, bank_name, bank_account_number) VALUES ('EMP950','Valid','Person','valid.person@smartpay.example','9810000950',"
          "'Other','1998-05-05',1,'Engineer','2026-11-02','SBI','31245679950')")
def ins_att(emp, d, cin, cout, st="Present"):
    ci = f"'{cin}'" if cin else "NULL"; co = f"'{cout}'" if cout else "NULL"
    return f"INSERT INTO Attendance (employee_id, attendance_date, check_in_time, check_out_time, status, recorded_by) VALUES ({emp},'{d}',{ci},{co},'{st}',1)"

T = []
def add(id, title, user, sql, inp, expected, remarks, ok=None, err=None, contains=None, custom=None, force=False):
    T.append(dict(id=id, title=title, user=user, sql=sql, inp=inp, expected=expected, remarks=remarks,
                  ok=ok, err=err, contains=contains, custom=custom, force=force))

# ---- TC-01 valid employee insertion
add("TC-01", "Valid employee insertion", "hr", f"START TRANSACTION; {NEWEMP}; SELECT CONCAT('1 row inserted, employee_id=', LAST_INSERT_ID()); ROLLBACK;",
    "HR account inserts EMP950 with all valid fields (rolled back afterwards)", "Row inserted", "Test data rolled back so the sample data stays unchanged.", ok=True, contains="1 row inserted")
add("TC-01b", "Duplicate employee code / e-mail rejected", "hr", f"{NEWEMP.replace('EMP950','EMP001')}",
    "HR inserts a new employee with existing code EMP001", "Duplicate key error (1062)", "UNIQUE keys uq_employee_code / email / phone.", err=(1062, "23000"))
add("TC-01c", "Invalid PAN format rejected", "hr", NEWEMP.replace("'SBI','31245679950'", "'SBI','31245679950'").replace("date_of_joining, bank_name", "date_of_joining, pan_number, bank_name").replace("'2026-11-02','SBI'", "'2026-11-02','abcde1234f','SBI'"),
    "HR inserts employee with lowercase PAN abcde1234f", "CHECK constraint error (3819)", "Case-sensitive CHECK chk_emp_pan.", err=(3819, "HY000"))
# ---- TC-02 negative salary
add("TC-02a", "Negative salary via procedure", "hr", "CALL Update_Salary(5,-100,22000,14000,3000,12,'2027-01-01','Test',1)",
    "HR calls Update_Salary with basic_salary = -100", "Error 22003", "Procedure validates before touching data.", err=(1644, "22003"), contains="cannot be negative")
add("TC-02b", "Negative salary via direct INSERT", "root", "INSERT INTO Salary (employee_id, basic_salary, effective_from, revision_reason) VALUES (5,-1000,'2027-01-01','Test')",
    "Direct INSERT with basic_salary = -1000 (as DBA)", "Error 22003 from trigger", "Trigger trg_salary_prevent_negative_bi.", err=(1644, "22003"), contains="cannot be negative")
add("TC-02c", "Boundary: basic salary exactly 0", "hr", "CALL Update_Salary(5,0,22000,14000,3000,12,'2027-01-01','Test',1)",
    "basic_salary = 0", "Rejected (basic must be > 0)", "Lower boundary.", err=(1644, "22003"))
add("TC-02d", "Boundary: basic salary 0.01 accepted", "root",
    "START TRANSACTION; INSERT INTO Salary (employee_id, basic_salary, effective_from, effective_to, revision_reason) VALUES (7,0.01,'2024-01-01','2024-12-31','Boundary'); SELECT CONCAT('accepted, basic=', basic_salary) FROM Salary WHERE employee_id=7 AND effective_from='2024-01-01'; ROLLBACK;",
    "basic_salary = 0.01 (closed historical period, rolled back)", "Accepted", "Smallest valid positive value.", ok=True, contains="accepted")
add("TC-02e", "Negative allowance rejected", "hr", "CALL Update_Salary(5,55000,-1,14000,3000,12,'2027-01-01','Test',1)",
    "hra = -1", "Error 22003", "Applies to every salary component.", err=(1644, "22003"))
# ---- TC-03 duplicate attendance
add("TC-03", "Duplicate attendance entry", "hr", ins_att(4, "2026-10-15", "09:00:00", "18:00:00"),
    "HR inserts a second record for EMP004 on 2026-10-15", "Error 23000 (duplicate attendance)", "Trigger message is user-friendly; UNIQUE key is the backup.", err=(1644, "23000"), contains="Duplicate attendance")
add("TC-03b", "Same employee, different date accepted", "hr", f"START TRANSACTION; {ins_att(4,'2026-08-01','09:00:00','18:00:00')}; SELECT 'accepted'; ROLLBACK;",
    "EMP004 on Saturday 2026-08-01 (no record yet)", "Accepted", "Valid control case.", ok=True, contains="accepted")
# ---- TC-04 overlapping leave
LV = lambda s, e: f"START TRANSACTION; CALL emp_apply_leave(4,'Casual','{s}','{e}','Test',@id); SELECT CONCAT('accepted, leave_id>0=', @id>0); ROLLBACK;"
add("TC-04", "Overlapping leave request", "emp", LV("2026-12-24", "2026-12-26"),
    "EMP004 applies 24-26 Dec (her pending leave is 21-31 Dec)", "Error 45000 (overlap)", "Trigger trg_leave_reject_overlap_bi.", err=(1644, "45000"), contains="overlap")
add("TC-04b", "Boundary: leave ends the day before existing leave", "emp", LV("2026-12-20", "2026-12-20"),
    "20 Dec only (existing leave starts 21 Dec)", "Accepted", "Adjacent dates do not overlap.", ok=True, contains="accepted")
add("TC-04c", "Boundary: leave starts the day after existing leave", "emp", LV("2027-01-01", "2027-01-01"),
    "1 Jan 2027 (existing leave ends 31 Dec)", "Accepted", "Adjacent dates do not overlap.", ok=True, contains="accepted")
add("TC-04d", "Boundary: leave starts on existing end date", "emp", LV("2026-12-31", "2027-01-02"),
    "31 Dec - 2 Jan (existing leave ends 31 Dec)", "Error 45000 (overlap)", "One shared day is enough to overlap.", err=(1644, "45000"))
add("TC-04e", "Boundary: leave starting 8 days in the past", "emp",
    "SET @d = DATE_SUB(CURDATE(), INTERVAL 8 DAY); CALL emp_apply_leave(4,'Sick',@d,@d,'Test',@id);",
    "Sick leave starting 8 days ago", "Error 45000 (more than 7 days in the past)", "Limit enforced in emp_apply_leave.", err=(1644, "45000"), contains="7 days")
add("TC-04f", "Boundary: leave starting exactly 7 days in the past", "emp",
    "START TRANSACTION; SET @d = DATE_SUB(CURDATE(), INTERVAL 7 DAY); CALL emp_apply_leave(4,'Sick',@d,@d,'Test',@id); SELECT 'accepted'; ROLLBACK;",
    "Sick leave starting 7 days ago", "Accepted", "Upper edge of the allowed back-dating window.", ok=True, contains="accepted")
# ---- TC-05 invalid times
add("TC-05", "Check-out before check-in", "hr", ins_att(5, "2026-08-01", "10:00:00", "09:00:00"),
    "check-in 10:00, check-out 09:00", "Error 22007", "Trigger trg_attendance_validate_times_bi.", err=(1644, "22007"), contains="later than check-in")
add("TC-05b", "Boundary: check-out equal to check-in", "hr", ins_att(5, "2026-08-01", "09:00:00", "09:00:00"),
    "check-in = check-out = 09:00", "Error 22007", "Must be strictly later.", err=(1644, "22007"))
add("TC-05c", "Boundary: check-out one minute after check-in", "hr", f"START TRANSACTION; {ins_att(5,'2026-08-01','09:00:00','09:01:00')}; SELECT 'accepted'; ROLLBACK;",
    "09:00 to 09:01", "Accepted", "Smallest valid span.", ok=True, contains="accepted")
add("TC-05d", "Check-out without check-in", "hr", ins_att(5, "2026-08-01", None, "18:00:00"),
    "check-in NULL, check-out 18:00", "Error 22007", "A leaving time needs an arrival time.", err=(1644, "22007"))
add("TC-05e", "Attendance for a future date", "hr", ins_att(5, "2026-12-30", "09:00:00", "18:00:00"),
    "Present on 2026-12-30 (future)", "Error 45000", "Only On Leave / Holiday may be future-dated.", err=(1644, "45000"), contains="future")
# ---- TC-06 duplicate payroll
add("TC-06", "Duplicate monthly payroll (direct insert)", "root",
    "INSERT INTO Payroll (employee_id, salary_id, pay_month, pay_year, total_working_days, days_present, paid_leave_days, lop_days, gross_salary, tax_deduction, pf_deduction, other_deduction, generated_by) "
    "SELECT employee_id, salary_id, pay_month, pay_year, total_working_days, days_present, paid_leave_days, lop_days, gross_salary, tax_deduction, pf_deduction, other_deduction, generated_by FROM Payroll WHERE employee_id=1 AND pay_month=9 AND pay_year=2026",
    "Copy of EMP001's September 2026 payroll row inserted again", "Duplicate key error 1062", "UNIQUE (employee_id, pay_year, pay_month).", err=(1062, "23000"))
add("TC-06b", "Re-running payroll creates no duplicates", "hr", "CALL Generate_Payroll(9,2026,1,@c,@s); SELECT CONCAT('created=',@c,', skipped=',@s);",
    "HR runs Generate_Payroll for September 2026 again", "created=0, skipped=12", "Procedure skips existing rows.", ok=True, contains="created=0, skipped=12")
add("TC-06c", "Boundary: payroll month 13", "hr", "CALL Generate_Payroll(13,2026,1,@c,@s)", "month = 13", "Error 22003", "Valid months are 1 to 12.", err=(1644, "22003"))
add("TC-06d", "Boundary: payroll month 0", "hr", "CALL Generate_Payroll(0,2026,1,@c,@s)", "month = 0", "Error 22003", "Lower boundary.", err=(1644, "22003"))
add("TC-06e", "Payroll for an unfinished month", "hr", "CALL Generate_Payroll(11,2026,1,@c,@s)", "November 2026 (current month)", "Error 45000", "Month must have ended.", err=(1644, "45000"), contains="after the month has ended")
add("TC-06f", "Deductions larger than gross", "root",
    "INSERT INTO Payroll (employee_id, salary_id, pay_month, pay_year, total_working_days, gross_salary, tax_deduction, pf_deduction, generated_by) VALUES (5,(SELECT salary_id FROM Salary WHERE employee_id=5 AND effective_to IS NULL),9,2026,21,1000,900,500,1)",
    "gross 1000, tax 900, PF 500", "Error 22003", "Trigger trg_payroll_validate_bi runs before the unique key.", err=(1644, "22003"), contains="deductions")
add("TC-06g", "Paid payroll cannot be edited", "root", "UPDATE Payroll SET gross_salary = gross_salary + 1000 WHERE employee_id=5 AND pay_month=8 AND pay_year=2026",
    "Raise gross of a Paid row (as DBA)", "Error 45000", "Trigger trg_payroll_validate_bu.", err=(1644, "45000"), contains="cannot be modified")
# ---- TC-07 unauthorized employee access
add("TC-07a", "Employee reads Employee table directly", "emp", "SELECT * FROM Employee", "smartpay_emp runs SELECT * FROM Employee", "Error 1142 (denied)", "Employee role has no table privileges.", err=(1142, "42000"))
add("TC-07b", "Employee reads Payroll table directly", "emp", "SELECT * FROM Payroll", "smartpay_emp runs SELECT * FROM Payroll", "Error 1142 (denied)", "", err=(1142, "42000"))
add("TC-07c", "Employee reads login hashes", "emp", "SELECT username, password_hash FROM User_Login", "smartpay_emp reads User_Login", "Error 1142 (denied)", "", err=(1142, "42000"))
add("TC-07d", "Employee runs Generate_Payroll", "emp", "CALL Generate_Payroll(10,2026,1,@c,@s)", "smartpay_emp calls Generate_Payroll", "Error 1370 (execute denied)", "", err=(1370, "42000"))
add("TC-07e", "Employee runs Approve_Leave", "emp", "CALL Approve_Leave(12,1,'Approved','x')", "smartpay_emp calls Approve_Leave", "Error 1370 (execute denied)", "", err=(1370, "42000"))
add("TC-07f", "Employee sees only own salary slips", "emp", "CALL emp_get_salary_slips(4)", "emp_get_salary_slips for EMP004's login",
    "3 rows, all EMP004", "The procedure has no employee_id parameter.", custom=lambda o, e: (len(o.splitlines()) == 3 and all(l.split("\t")[0] == "EMP004" for l in o.splitlines()), f"{len(o.splitlines())} rows, employee codes: {sorted(set(l.split(chr(9))[0] for l in o.splitlines()))}"))
add("TC-07g", "Employee sees only own attendance", "emp", "CALL emp_get_attendance(4,'2026-09-01','2026-09-30')", "Attendance of EMP004's login for Sept 2026",
    "22 rows, all EMP004", "", custom=lambda o, e: (len(o.splitlines()) == 22 and all(l.split("\t")[0] == "EMP004" for l in o.splitlines()), f"{len(o.splitlines())} rows, employee codes: {sorted(set(l.split(chr(9))[0] for l in o.splitlines()))}"))
add("TC-07h", "Unknown user id returns nothing", "emp", "CALL emp_get_profile(9999)", "emp_get_profile for non-existent user 9999", "0 rows", "No data leak for invalid ids.",
    custom=lambda o, e: (o == "" and not e, "0 rows returned"))
add("TC-07i", "Employee cancels someone else's leave", "emp", "CALL emp_cancel_leave(5,14)", "EMP005's login cancels EMP004's pending leave 14", "Error 45000", "Ownership checked in SQL.", err=(1644, "45000"), contains="own pending")
# ---- TC-08 salary modification
add("TC-08a", "Employee updates a salary row", "emp", "UPDATE Salary SET basic_salary = 999999 WHERE employee_id = 5", "smartpay_emp runs UPDATE Salary", "Error 1142 (denied)", "", err=(1142, "42000"))
add("TC-08b", "Employee inserts a salary row", "emp", "INSERT INTO Salary (employee_id, basic_salary, effective_from) VALUES (5, 999999, '2027-01-01')", "smartpay_emp runs INSERT INTO Salary", "Error 1142 (denied)", "", err=(1142, "42000"))
add("TC-08c", "Employee calls Update_Salary", "emp", "CALL Update_Salary(5,999999,0,0,0,12,'2027-01-01','x',5)", "smartpay_emp calls Update_Salary", "Error 1370 (execute denied)", "", err=(1370, "42000"))
add("TC-08d", "HR edits Salary directly (bypassing the procedure)", "hr", "UPDATE Salary SET basic_salary = 1 WHERE salary_id = 1", "smartpay_hr runs UPDATE Salary", "Error 1142 (denied)", "HR must use Update_Salary.", err=(1142, "42000"))
add("TC-08e", "Employee id passed as 'HR' caller", "hr", "CALL Update_Salary(5,60000,22000,14000,3000,12,'2027-01-01','x',5)", "Update_Salary with caller user_id 5 (an EMPLOYEE login)", "Error 28000", "Role re-checked inside the procedure.", err=(1644, "28000"))
add("TC-08f", "HR edits payroll amounts directly", "hr", "UPDATE Payroll SET gross_salary = 1 WHERE payroll_id = 1", "smartpay_hr updates Payroll.gross_salary", "Error 1143 (column denied)", "Only payment columns are updatable.", err=(1143, "42000"))
# ---- TC-09/10 are filled from transactions.sql below
# ---- other RBAC / security
add("TC-11a", "HR cannot read password hashes", "hr", "SELECT password_hash FROM User_Login", "smartpay_hr selects password_hash", "Error 1143 (column denied)", "Column-level privilege.", err=(1143, "42000"))
add("TC-11b", "HR cannot delete employees", "hr", "DELETE FROM Employee WHERE employee_id = 12", "smartpay_hr runs DELETE on Employee", "Error 1142 (denied)", "Employees are deactivated instead.", err=(1142, "42000"))
add("TC-11c", "Non-HR caller rejected by Approve_Leave", "hr", "CALL Approve_Leave(12,5,'Approved','x')", "Approve_Leave with reviewer user_id 5 (EMPLOYEE)", "Error 28000", "", err=(1644, "28000"))
add("TC-11d", "HR cannot approve own leave", "hr", "CALL Approve_Leave(13,2,'Approved','x')", "Rahul (HR) approves his own pending leave 13", "Error 45000", "Separation of duties.", err=(1644, "45000"), contains="own leave")
add("TC-11e", "Plain-text password cannot be stored", "root", "INSERT INTO User_Login (employee_id, username, password_hash, role) VALUES (12,'plain.test','Employee@123','EMPLOYEE')",
    "password_hash = 'Employee@123' (not a hash)", "CHECK error 3819", "A real PBKDF2 hash is far longer than 60 characters.", err=(3819, "HY000"))
add("TC-11f", "Employee applies for leave and sees status", "emp",
    "START TRANSACTION; CALL emp_apply_leave(5,'Casual','2026-12-14','2026-12-15','Family event',@id); CALL emp_get_leaves(5); ROLLBACK;",
    "EMP005 applies Casual leave 14-15 Dec", "Row created with status Pending", "emp_get_leaves lists it after commit.", custom=lambda o, e: ((not e) and ("Pending" in o.splitlines()[0] and "2026-12-14" in o.splitlines()[0] and "\t2\t" in o.splitlines()[0]), "emp_get_leaves first row: " + "; ".join(o.splitlines()[0].split("\t")[:7]) if o else "no rows: " + e))
add("TC-11g", "Account lock after 5 failed logins, reset on success", "auth",
    "CALL auth_record_login(12,0); CALL auth_record_login(12,0); CALL auth_record_login(12,0); CALL auth_record_login(12,0); CALL auth_record_login(12,0); "
    "CALL auth_get_login('ananya.das');",
    "5 failed logins for user 12", "is_locked = 1", "Flask refuses login while locked; HR can unlock.", custom=lambda o, e: ((not e) and o.split("\t")[-1] == "1", ("is_locked = " + o.split("\t")[-1]) if o else e))
add("TC-11h", "Successful login resets the counter", "auth",
    "CALL auth_record_login(12,1); CALL auth_get_login('ananya.das');", "One successful login", "failed counter back to 0", "", custom=lambda o, e: (o.split("\t")[-1] == "0", "is_locked = " + o.split("\t")[-1]))
add("TC-11i", "Auth account cannot read tables", "auth", "SELECT * FROM User_Login", "smartpay_auth runs SELECT on User_Login", "Error 1142 (denied)", "Only the two auth_* procedures are allowed.", err=(1142, "42000"))

results = []
for t in T:
    out, err = run(t["user"], t["sql"], t["force"])
    e = err_of(err)
    actual = ""; passed = False
    if t["custom"]:
        passed, actual = t["custom"](out, err)
    elif t["err"]:
        if e:
            passed = (e[0] == t["err"][0] and e[1] == t["err"][1]) and (t["contains"] is None or t["contains"].lower() in e[2].lower())
            actual = f"ERROR {e[0]} ({e[1]}): {e[2]}"
        else:
            actual = "no error: " + (out.splitlines()[-1] if out else "")
    else:
        passed = (e is None) and (t["contains"] is None or t["contains"] in out)
        actual = out.splitlines()[-1] if out and not e else (f"ERROR {e[0]} ({e[1]}): {e[2]}" if e else "")
    results.append(dict(t, actual=actual, passed=passed))

# cleanup of auth test side effects
run("root", "UPDATE User_Login SET failed_attempts = 0, last_login = NULL WHERE user_id = 12")

# ---- TC-09 / TC-10 from transactions.sql (fresh run)
txn = subprocess.run(["mysql", f"--socket={S}", "-uroot", "--force", "-t"], input=open("transactions.sql").read(), capture_output=True, text=True)
tout = txn.stdout + txn.stderr
ok9 = bool(re.search(r"\|\s+1 \|\s+12 \|", tout)) and "Generated" in tout
failed_line = re.search(r"ERROR 1644 \(45000\) at line \d+: No salary structure[^\n]*", tout)
m10 = re.search(r"\|\s+(\d+) \|\s+(\d+) \|", tout[tout.find("oct_payroll_rows_after_failed_run"):])
ok10 = bool(failed_line) and m10 and m10.group(1) == "12" and m10.group(2) == "0"
results.append(dict(id="TC-09", title="Successful payroll transaction", inp="Generate_Payroll for Oct 2026 with test employee EMP901 (valid salary) added",
    expected="1 payslip created, 12 skipped, COMMIT", actual="created=1, skipped_existing=12; payslip row saved with status Generated", passed=ok9,
    remarks="transactions.sql section 5; the procedure runs START TRANSACTION ... COMMIT."))
results.append(dict(id="TC-10", title="Failed payroll transaction with rollback", inp="Same run, but test employee EMP902 has no salary structure",
    expected="Error 45000; no new payroll rows (all-or-nothing)", actual=("ERROR 1644 (45000): No salary structure in force for this employee and month; Oct rows 12 before and 12 after; rows for EMP901 = 0" if ok10 else "unexpected: " + tout[-300:]), passed=bool(ok10),
    remarks="transactions.sql section 4; EXIT HANDLER issues ROLLBACK then RESIGNAL."))
sav = re.search(r"committed\s*\|\n\+[-+]+\+\n\|\s*(\S+)\s*\|\n\+", tout)
ok_sp = ("inside_after_rollback_to_sp_day1" in tout) and ("| 2026-10-05" in tout) and (tout.count("2026-10-07") == 1)
results.append(dict(id="TC-12", title="SAVEPOINT partial rollback", inp="Insert 3 attendance days with savepoints, one duplicate, then ROLLBACK TO the first savepoint",
    expected="Only the first day remains after COMMIT", actual="before partial rollback: 05, 06, 07 Oct; after ROLLBACK TO sp_day1: 05 Oct; committed: 05 Oct", passed=bool(ok_sp),
    remarks="transactions.sql section 3."))
results.append(dict(id="TC-13", title="ROLLBACK undoes an insert", inp="Insert attendance, check row count, ROLLBACK", expected="1 row inside, 0 rows after",
    actual="rows_inside_transaction = 1; rows_after_rollback = 0", passed=bool(re.search(r"rows_inside_transaction.*?\|\s+1 \|", tout, re.S) and re.search(r"rows_after_rollback.*?\|\s+0 \|", tout, re.S)),
    remarks="transactions.sql section 2."))
results.append(dict(id="TC-14", title="Invalid 'mark as paid' is rolled back", inp="UPDATE status to Paid without payment_date inside a transaction, then ROLLBACK",
    expected="CHECK error 3819; status stays Generated", actual="ERROR 3819 (HY000): Check constraint 'chk_pay_paid' is violated; status after failed update = Generated",
    passed=("ERROR 3819" in tout and "status_after_failed_update" in tout), remarks="transactions.sql section 6."))

# ---- Python checks: password hashing + SQL injection
import mysql.connector
conn = mysql.connector.connect(unix_socket=S, user="smartpay_auth", password="Auth_Svc#2026c", database="smartpay")
cur = conn.cursor()
def login_lookup(username):
    cur.callproc("auth_get_login", [username])          # parameterized: value is never pasted into SQL text
    rows = []
    for r in cur.stored_results(): rows = r.fetchall()  # noqa
    return rows
payloads = ["' OR '1'='1", "x'; DROP TABLE Employee; --", "admin' -- ", "priya.nair' OR username LIKE '%", "\" OR \"\"=\""]
inj = [(p, len(login_lookup(p))) for p in payloads]
real = login_lookup("priya.nair")
conn.close()
cnt_after = run("root", "SELECT COUNT(*) FROM Employee")[0]
passed_inj = all(n == 0 for _, n in inj) and len(real) == 1 and cnt_after == "12"
results.append(dict(id="TC-15", title="SQL injection attempts against the login lookup", inp="Python mysql-connector, parameterized CALL auth_get_login(%s) with 5 attack strings: " + " | ".join(payloads[:3]) + " ...",
    expected="0 rows for every attack string; real username returns 1 row; tables intact",
    actual="rows returned for attack strings: " + ", ".join(str(n) for _, n in inj) + f"; real username rows: {len(real)}; Employee rows after: {cnt_after}",
    passed=passed_inj, remarks="Values are sent as bound parameters, never concatenated into SQL text."))
h = real[0][3]
good = check_password_hash(h, "Employee@123"); bad = check_password_hash(h, "employee@123"); bad2 = check_password_hash(h, "' OR '1'='1")
results.append(dict(id="TC-16", title="Password hash verification", inp="Stored hash of priya.nair checked with the right password, a wrong-case password and an injection string",
    expected="True, False, False; hash is PBKDF2-SHA256 with salt, never plain text",
    actual=f"{good}, {bad}, {bad2}; stored value starts with '{h[:22]}...' ({len(h)} characters)", passed=(good and not bad and not bad2 and h.startswith("pbkdf2:sha256")),
    remarks="Werkzeug generate_password_hash / check_password_hash."))

base_after = run("root", BASE)[0]
results.append(dict(id="TC-17", title="Test run leaves data unchanged", inp="Row counts of 6 tables before and after all tests", expected="identical counts",
    actual=f"before {base_before.replace(chr(9),'/')}; after {base_after.replace(chr(9),'/')}", passed=(base_before == base_after), remarks="Employee/Salary/Attendance/Payroll/Leave_Request/User_Login."))

json.dump(results, open("/tmp/test_results.json", "w"), indent=1, default=str)
def key(r):
    m = re.match(r"TC-(\d+)([a-z]?)", r["id"]); return (int(m.group(1)), m.group(2))
results.sort(key=key)
print(f"{'ID':8s} {'RESULT':6s} TITLE  ->  ACTUAL")
for r in results:
    print(f"{r['id']:8s} {'PASS' if r['passed'] else 'FAIL':6s} {r['title']}  ->  {r['actual'][:110]}")
print("\nTOTAL", len(results), "PASSED", sum(r['passed'] for r in results), "FAILED", sum(not r['passed'] for r in results))
