-- =====================================================================
-- SmartPay Phase 3: indexes.sql   (run AFTER the Phase 1-2 files; run once)
-- Adds indexes only. No table or column is changed.
-- Indexes that already exist automatically (PK, UNIQUE, FK) are NOT repeated:
--   Attendance(employee_id, attendance_date)   -> one employee's history
--   Payroll(employee_id, pay_year, pay_month)  -> one payslip lookup
--   FK indexes on department_id, employee_id, leave_id, ...
-- =====================================================================
USE smartpay;

-- 1. Attendance: date-range reports (1, 3, 7, 8) filter on attendance_date and read
--    employee_id, status and is_late. The existing UNIQUE (employee_id, attendance_date)
--    cannot serve a date-first range, so MySQL scanned the whole table. This covering index
--    answers those reports from the index alone.
CREATE INDEX idx_attendance_date_cover
    ON Attendance (attendance_date, employee_id, status, is_late);

-- 2. Payroll: the HR payroll register (all payslips of one month) and bulk "mark as paid"
--    filter on (pay_year, pay_month) without an employee. The existing UNIQUE key starts
--    with employee_id, so it cannot be used for that.
CREATE INDEX idx_payroll_period
    ON Payroll (pay_year, pay_month);

-- 3. Leave_Request: the HR "pending approvals" list and yearly leave utilization filter on
--    status and start_date (pending requests are a small fraction of all requests).
CREATE INDEX idx_leave_status_start
    ON Leave_Request (status, start_date);

ANALYZE TABLE Attendance, Payroll, Leave_Request;

-- To undo:  DROP INDEX idx_attendance_date_cover ON Attendance;
--           DROP INDEX idx_payroll_period        ON Payroll;
--           DROP INDEX idx_leave_status_start    ON Leave_Request;
--
-- Deliberately NOT indexed: Employee.employment_status and Payroll.payment_status (very few
-- distinct values), Employee names (Phase 5 search uses LIKE '%text%', which no B-tree helps),
-- and Salary (the UNIQUE (employee_id, effective_from) key already serves the salary lookup).
