-- =====================================================================
-- SmartPay Phase 4: transactions.sql   (run as root AFTER security.sql)
-- Demonstrates START TRANSACTION, COMMIT, ROLLBACK, SAVEPOINT and atomic payroll.
-- It creates two TEST employees (EMP901, EMP902) and removes them again in section 8,
-- so the sample data is unchanged afterwards. Run the whole file in ONE session.
-- Statement errors are expected in sections 3, 5 and 7; use:  mysql --force < transactions.sql
-- =====================================================================
USE smartpay;
SET autocommit = 1;

SELECT '1. COMMIT: create a test employee and salary as one unit of work' AS section;
START TRANSACTION;
INSERT INTO Employee (employee_code, first_name, last_name, email, phone, gender, date_of_birth, department_id,
                      designation, date_of_joining, bank_name, bank_account_number)
VALUES ('EMP901', 'Txn', 'Tester', 'txn.tester@smartpay.example', '9810000901', 'Other', '1999-01-01', 1,
        'QA Intern', '2026-06-01', 'SBI', '31245679901');
SET @e901 = LAST_INSERT_ID();
INSERT INTO Salary (employee_id, basic_salary, hra, special_allowance, other_allowance, effective_from, revision_reason, created_by)
VALUES (@e901, 45000, 18000, 9000, 2000, '2026-06-01', 'Joining salary', 1);
COMMIT;
SELECT employee_code, (SELECT COUNT(*) FROM Salary s WHERE s.employee_id = e.employee_id) AS salary_rows
  FROM Employee e WHERE employee_id = @e901;

SELECT '2. ROLLBACK: a change is undone completely' AS section;
START TRANSACTION;
INSERT INTO Attendance (employee_id, attendance_date, check_in_time, check_out_time, status, recorded_by)
VALUES (@e901, '2026-10-01', '09:00:00', '18:00:00', 'Present', 1);
SELECT COUNT(*) AS rows_inside_transaction FROM Attendance WHERE employee_id = @e901;
ROLLBACK;
SELECT COUNT(*) AS rows_after_rollback FROM Attendance WHERE employee_id = @e901;

SELECT '3. SAVEPOINT: undo part of a transaction, keep the rest' AS section;
START TRANSACTION;
INSERT INTO Attendance (employee_id, attendance_date, check_in_time, check_out_time, status, recorded_by)
VALUES (@e901, '2026-10-05', '09:00:00', '18:00:00', 'Present', 1);
SAVEPOINT sp_day1;
INSERT INTO Attendance (employee_id, attendance_date, check_in_time, check_out_time, status, recorded_by)
VALUES (@e901, '2026-10-06', '09:00:00', '18:00:00', 'Present', 1);
SAVEPOINT sp_day2;
-- this one fails (duplicate); only this statement is undone
INSERT INTO Attendance (employee_id, attendance_date, check_in_time, check_out_time, status, recorded_by)
VALUES (@e901, '2026-10-06', '09:05:00', '18:05:00', 'Present', 1);
ROLLBACK TO SAVEPOINT sp_day2;
INSERT INTO Attendance (employee_id, attendance_date, check_in_time, check_out_time, status, recorded_by)
VALUES (@e901, '2026-10-07', '09:00:00', '18:00:00', 'Present', 1);
SELECT attendance_date AS inside_before_partial_rollback FROM Attendance WHERE employee_id = @e901 ORDER BY attendance_date;
ROLLBACK TO SAVEPOINT sp_day1;                 -- discards 06-Oct and 07-Oct, keeps 05-Oct
SELECT attendance_date AS inside_after_rollback_to_sp_day1 FROM Attendance WHERE employee_id = @e901 ORDER BY attendance_date;
RELEASE SAVEPOINT sp_day1;
COMMIT;
SELECT attendance_date AS committed FROM Attendance WHERE employee_id = @e901 ORDER BY attendance_date;

SELECT '4. FAILED payroll run: EMP902 has no salary structure, so the whole run is rolled back' AS section;
INSERT INTO Employee (employee_code, first_name, last_name, email, phone, gender, date_of_birth, department_id,
                      designation, date_of_joining, bank_name, bank_account_number)
VALUES ('EMP902', 'Txn', 'NoSalary', 'txn.nosalary@smartpay.example', '9810000902', 'Other', '1999-01-01', 1,
        'Intern', '2026-06-01', 'SBI', '31245679902');
SET @e902 = LAST_INSERT_ID();
SELECT COUNT(*) AS oct_payroll_rows_before FROM Payroll WHERE pay_year = 2026 AND pay_month = 10;
CALL Generate_Payroll(10, 2026, 1, @created, @skipped);
SELECT COUNT(*) AS oct_payroll_rows_after_failed_run,
       SUM(employee_id = @e901) AS rows_for_emp901_should_be_0
  FROM Payroll WHERE pay_year = 2026 AND pay_month = 10;

SELECT '5. FIX the cause and run again: successful atomic payroll' AS section;
DELETE FROM Employee WHERE employee_id = @e902;
CALL Generate_Payroll(10, 2026, 1, @created, @skipped);
SELECT @created AS created, @skipped AS skipped_existing;
SELECT employee_id = @e901 AS is_emp901, total_working_days, days_present, lop_days, gross_salary,
       tax_deduction, pf_deduction, other_deduction, net_salary, payment_status
  FROM Payroll WHERE employee_id = @e901 AND pay_year = 2026 AND pay_month = 10;

SELECT '6. Atomic "mark as paid": invalid update rolled back, valid update committed' AS section;
START TRANSACTION;
UPDATE Payroll SET payment_status = 'Paid'                -- no payment_date: violates chk_pay_paid
 WHERE employee_id = @e901 AND pay_year = 2026 AND pay_month = 10;
ROLLBACK;
SELECT payment_status AS status_after_failed_update FROM Payroll WHERE employee_id = @e901 AND pay_month = 10;
START TRANSACTION;
UPDATE Payroll SET payment_status = 'Paid', payment_date = '2026-11-02'
 WHERE employee_id = @e901 AND pay_year = 2026 AND pay_month = 10;
COMMIT;
SELECT payment_status AS status_after_valid_update, payment_date FROM Payroll WHERE employee_id = @e901 AND pay_month = 10;

SELECT '7. A paid payroll row can no longer be changed' AS section;
UPDATE Payroll SET gross_salary = gross_salary + 1000 WHERE employee_id = @e901 AND pay_year = 2026 AND pay_month = 10;

SELECT '8. CLEANUP: remove test data, sample data is unchanged' AS section;
DELETE FROM Payroll    WHERE employee_id = @e901;
DELETE FROM Attendance WHERE employee_id = @e901;
DELETE FROM Salary     WHERE employee_id = @e901;
DELETE FROM Employee   WHERE employee_id = @e901;
SELECT (SELECT COUNT(*) FROM Employee)   AS employees,  (SELECT COUNT(*) FROM Salary)  AS salaries,
       (SELECT COUNT(*) FROM Attendance) AS attendance, (SELECT COUNT(*) FROM Payroll) AS payroll;
