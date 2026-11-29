USE smartpay;
SELECT '--- F1: functions' AS demo;
SELECT Get_Weekdays_In_Month(9,2026) AS weekdays_sep_2026, Get_Leave_Quota('Casual') AS casual_quota, Get_Leave_Quota('Unpaid') AS unpaid_quota;
SELECT employee_id, CONCAT(first_name,' ',last_name) AS employee,
       Calculate_Attendance_Percentage(employee_id, 9, 2026) AS att_pct_sep,
       Get_Net_Salary(employee_id, 9, 2026) AS net_sep
FROM Employee ORDER BY employee_id;
SELECT Get_Net_Salary(4, 11, 2026) AS net_not_generated;
SELECT Get_Net_Salary(4, 13, 2026) AS bad_month;

SELECT '--- P1: Calculate_Gross_Salary (employee 7, Sep 2026: 5 unpaid-leave days + absences)' AS demo;
CALL Calculate_Gross_Salary(7, 9, 2026, @sid, @wd, @pres, @paid, @lop, @full, @gross, @eb);
SELECT @sid salary_id, @wd working_days, @pres days_present, @paid paid_leave, @lop lop_days, @full full_gross, @gross earned_gross, @eb earned_basic;
CALL Calculate_Gross_Salary(99, 9, 2026, @sid, @wd, @pres, @paid, @lop, @full, @gross, @eb);

SELECT '--- P2: Calculate_Tax' AS demo;
CALL Calculate_Tax(0, @t0);  CALL Calculate_Tax(26000, @t1); CALL Calculate_Tax(50000, @t2);
CALL Calculate_Tax(125000, @t3); CALL Calculate_Tax(200000, @t4);
SELECT @t0 AS gross_0, @t1 AS gross_26000, @t2 AS gross_50000, @t3 AS gross_125000, @t4 AS gross_200000;
CALL Calculate_Tax(-1, @t5);

SELECT '--- P3: Generate_Payroll' AS demo;
CALL Generate_Payroll(10, 2026, 1, @c, @s);  SELECT @c AS created, @s AS skipped_existing;
CALL Generate_Payroll(11, 2026, 1, @c, @s);
CALL Generate_Payroll(10, 2026, 5, @c, @s);
CALL Generate_Payroll(13, 2026, 1, @c, @s);
SELECT '--- P3b: atomic rollback check' AS demo;
DELETE FROM Payroll WHERE pay_year = 2026 AND pay_month = 10;
INSERT INTO Employee (employee_code, first_name, last_name, email, phone, gender, date_of_birth, department_id,
                      designation, date_of_joining, bank_name, bank_account_number)
VALUES ('EMP013','Test','NoSalary','test.nosalary@smartpay.example','9810000013','Other','1999-01-01',1,'Intern','2026-06-01','SBI','31245678999');
CALL Generate_Payroll(10, 2026, 1, @c, @s);
SELECT COUNT(*) AS oct_rows_after_failed_run FROM Payroll WHERE pay_year = 2026 AND pay_month = 10;
DELETE FROM Employee WHERE employee_code = 'EMP013';
CALL Generate_Payroll(10, 2026, 1, @c, @s);  SELECT @c AS created_after_fix, @s AS skipped;

SELECT '--- P4: Approve_Leave' AS demo;
CALL Approve_Leave(13, 2, 'Approved', 'x');
CALL Approve_Leave(12, 5, 'Approved', 'x');
CALL Approve_Leave(1, 1, 'Approved', 'x');
CALL Approve_Leave(12, 1, 'Maybe', 'x');
CALL Approve_Leave(12, 1, 'Approved', 'Approved. Take care.');
SELECT leave_id, employee_id, leave_type, start_date, end_date, total_days, status, reviewed_by, review_remarks FROM Leave_Request WHERE leave_id = 12;
SELECT attendance_id, employee_id, attendance_date, status, leave_id, remarks FROM Attendance WHERE leave_id = 12;
CALL Approve_Leave(13, 1, 'Rejected', 'Month-end deadlines, please reschedule');
SELECT leave_id, status, reviewed_by, review_remarks FROM Leave_Request WHERE leave_id = 13;
INSERT INTO Leave_Request (employee_id, leave_type, start_date, end_date, reason) VALUES (10,'Sick','2026-12-01','2026-12-14','Long illness');
SET @quota_leave = LAST_INSERT_ID();
CALL Approve_Leave(@quota_leave, 1, 'Approved', 'x');
DELETE FROM Leave_Request WHERE leave_id = @quota_leave;

SELECT '--- P5: Update_Salary' AS demo;
CALL Update_Salary(7, 34000, 13600, 7000, 2000, 12.00, '2026-12-01', 'Confirmation increment', 1);
SELECT salary_id, employee_id, basic_salary, effective_from, effective_to, is_current, revision_reason FROM Salary WHERE employee_id = 7 ORDER BY effective_from;
CALL Update_Salary(7, 36000, 13600, 7000, 2000, 12.00, '2026-10-15', 'Backdated', 1);
CALL Update_Salary(7, -100, 13600, 7000, 2000, 12.00, '2027-01-01', 'Bad', 1);
CALL Update_Salary(7, 36000, 13600, 7000, 2000, 12.00, '2027-01-01', 'Not HR', 5);

SELECT '--- T1: duplicate attendance' AS demo;
INSERT INTO Attendance (employee_id, attendance_date, check_in_time, check_out_time, status) VALUES (4,'2026-10-15','09:00:00','18:00:00','Present');
SELECT '--- T2: check-out before check-in' AS demo;
INSERT INTO Attendance (employee_id, attendance_date, check_in_time, check_out_time, status) VALUES (4,'2026-11-02','10:00:00','09:00:00','Present');
SELECT '--- T2b: future date' AS demo;
INSERT INTO Attendance (employee_id, attendance_date, check_in_time, status) VALUES (4,'2026-11-30','09:00:00','Present');
SELECT '--- T3: overlapping leave' AS demo;
INSERT INTO Leave_Request (employee_id, leave_type, start_date, end_date, reason) VALUES (4,'Casual','2026-08-11','2026-08-12','Overlaps approved leave');
SELECT '--- T4: negative salary' AS demo;
INSERT INTO Salary (employee_id, basic_salary, effective_from, revision_reason) VALUES (5, -1000, '2027-01-01', 'Bad');
SELECT '--- T5: payroll validation' AS demo;
INSERT INTO Payroll (employee_id, salary_id, pay_month, pay_year, total_working_days, gross_salary, tax_deduction, pf_deduction, generated_by)
VALUES (5, 9, 9, 2026, 21, 1000, 900, 500, 1);
UPDATE Payroll SET gross_salary = gross_salary + 1000 WHERE employee_id = 5 AND pay_month = 8 AND pay_year = 2026;
SELECT '--- T6: self manager' AS demo;
UPDATE Employee SET manager_id = 4 WHERE employee_id = 4;
