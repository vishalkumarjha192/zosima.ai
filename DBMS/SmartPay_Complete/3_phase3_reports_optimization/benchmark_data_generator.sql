USE smartpay_bench;
SET SESSION cte_max_recursion_depth = 5000;
INSERT INTO Department(department_name) VALUES ('Engineering'),('HR'),('QA'),('Support'),('Sales');
INSERT INTO Employee (employee_code, first_name, last_name, email, phone, gender, date_of_birth, department_id,
                      designation, date_of_joining, bank_name, bank_account_number)
WITH RECURSIVE n AS (SELECT 1 AS i UNION ALL SELECT i + 1 FROM n WHERE i < 400)
SELECT CONCAT('EMP', LPAD(i, 4, '0')), CONCAT('First', i), CONCAT('Last', i), CONCAT('user', i, '@bench.example'),
       CONCAT('98', LPAD(i, 8, '0')), 'Other', '1990-01-01', 1 + MOD(i, 5), 'Engineer', '2024-01-01', 'SBI',
       CONCAT('9', LPAD(i, 11, '0'))
  FROM n;
INSERT INTO User_Login (employee_id, username, password_hash, role)
SELECT employee_id, CONCAT('user', employee_id), REPEAT('x', 64), IF(employee_id = 1, 'HR_ADMIN', 'EMPLOYEE') FROM Employee;
INSERT INTO Salary (employee_id, basic_salary, hra, special_allowance, other_allowance, effective_from, revision_reason, created_by)
SELECT employee_id, 40000 + MOD(employee_id, 40) * 1000, 16000, 8000, 2000, '2024-01-01', 'Joining salary', 1 FROM Employee;
INSERT INTO Attendance (employee_id, attendance_date, check_in_time, check_out_time, status, recorded_by)
WITH RECURSIVE days AS (
    SELECT DATE '2025-01-01' AS dt UNION ALL SELECT DATE_ADD(dt, INTERVAL 1 DAY) FROM days WHERE dt < '2026-10-31'),
b AS (
    SELECT e.employee_id, d.dt, MOD(e.employee_id * 31 + TO_DAYS(d.dt) * 17, 100) AS h
      FROM Employee e JOIN days d ON WEEKDAY(d.dt) < 5),
t AS (
    SELECT b.*, CASE WHEN h < 4 THEN 'Absent' WHEN h < 8 THEN 'Half Day' ELSE 'Present' END AS st,
           IF(MOD(h, 13) = 0, ADDTIME('09:35:00', SEC_TO_TIME(60 * MOD(h, 20))),
                              ADDTIME('08:50:00', SEC_TO_TIME(60 * MOD(h * 3 + employee_id, 40)))) AS tin FROM b)
SELECT employee_id, dt, IF(st <> 'Absent', tin, NULL),
       CASE st WHEN 'Present' THEN ADDTIME(tin, '08:45:00') WHEN 'Half Day' THEN ADDTIME(tin, '04:00:00') END, st, 1
  FROM t;
INSERT INTO Payroll (employee_id, salary_id, pay_month, pay_year, total_working_days, days_present, gross_salary,
                     tax_deduction, pf_deduction, other_deduction, payment_status, payment_date, generated_by)
WITH RECURSIVE m AS (SELECT DATE '2025-01-01' AS d UNION ALL SELECT DATE_ADD(d, INTERVAL 1 MONTH) FROM m WHERE d < '2026-10-01')
SELECT e.employee_id, s.salary_id, MONTH(m.d), YEAR(m.d), 21, 21, 66000, 3000, 4800, 200, 'Paid', LAST_DAY(m.d), 1
  FROM Employee e JOIN Salary s ON s.employee_id = e.employee_id CROSS JOIN m;
INSERT INTO Leave_Request (employee_id, leave_type, start_date, end_date, reason, status, reviewed_by, reviewed_on)
WITH RECURSIVE k AS (SELECT 1 AS k UNION ALL SELECT k + 1 FROM k WHERE k < 6),
x AS (SELECT e.employee_id, k.k, DATE_ADD('2025-01-06', INTERVAL MOD(e.employee_id * 7 + k.k * 53, 650) DAY) AS s
        FROM Employee e CROSS JOIN k)
SELECT employee_id, ELT(1 + MOD(employee_id + k, 3), 'Casual', 'Sick', 'Earned'), s, DATE_ADD(s, INTERVAL MOD(employee_id + k, 3) DAY),
       'Bench leave', IF(MOD(employee_id * k, 20) = 0, 'Pending', 'Approved'),
       IF(MOD(employee_id * k, 20) = 0, NULL, 1), IF(MOD(employee_id * k, 20) = 0, NULL, '2026-01-01 10:00:00')
  FROM x;
