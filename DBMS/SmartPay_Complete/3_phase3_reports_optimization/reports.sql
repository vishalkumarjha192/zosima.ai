-- =====================================================================
-- SmartPay Phase 3: reports.sql   (MySQL 8.0)
-- Uses the Phase 1 schema, Phase 2 routines and Phase 2 sample data.
-- Change the parameters below; every report reads them.
-- =====================================================================
USE smartpay;

SET @rep_year   = 2026;
SET @rep_month  = 9;
SET @month_start = DATE_ADD(MAKEDATE(@rep_year, 1), INTERVAL (@rep_month - 1) MONTH);
SET @month_end   = LAST_DAY(@month_start);
SET @range_from  = '2026-08-01';           -- multi-month reports (3, 7, 8)
SET @range_to    = '2026-10-31';
SET @slip_employee     = 4;                -- report 2
SET @late_min_count    = 2;                -- report 3: show employees with at least this many late marks
SET @absence_threshold = 3;                -- report 8: absence days in one month

-- ---------------------------------------------------------------------
-- REPORT 1: Monthly attendance summary for each employee
-- ---------------------------------------------------------------------
SELECT e.employee_code,
       CONCAT(e.first_name, ' ', e.last_name)           AS employee,
       d.department_name,
       SUM(a.status = 'Present')                        AS present_days,
       SUM(a.status = 'Half Day')                       AS half_days,
       SUM(a.status = 'Absent')                         AS absent_days,
       SUM(a.status = 'On Leave')                       AS leave_days,
       SUM(a.status = 'Holiday')                        AS holidays,
       COALESCE(SUM(a.is_late), 0)                      AS late_marks,
       ROUND(AVG(a.work_hours), 2)                      AS avg_work_hours,
       Calculate_Attendance_Percentage(e.employee_id, @rep_month, @rep_year) AS attendance_pct
  FROM Employee e
  JOIN Department d ON d.department_id = e.department_id
  LEFT JOIN Attendance a
         ON a.employee_id = e.employee_id
        AND a.attendance_date BETWEEN @month_start AND @month_end
 WHERE e.date_of_joining <= @month_end
   AND (e.date_of_exit IS NULL OR e.date_of_exit >= @month_start)
 GROUP BY e.employee_id, e.employee_code, e.first_name, e.last_name, d.department_name
 ORDER BY d.department_name, e.employee_code;

-- ---------------------------------------------------------------------
-- REPORT 2: Individual employee salary slip
-- ---------------------------------------------------------------------
SELECT p.payroll_id                                         AS slip_no,
       e.employee_code,
       CONCAT(e.first_name, ' ', e.last_name)               AS employee_name,
       e.designation,
       d.department_name,
       e.pan_number,
       e.bank_name,
       CONCAT('XXXXXX', RIGHT(e.bank_account_number, 4))    AS bank_account,
       DATE_FORMAT(STR_TO_DATE(CONCAT(p.pay_year, '-', p.pay_month, '-01'), '%Y-%m-%d'), '%M %Y') AS pay_period,
       p.total_working_days, p.days_present, p.paid_leave_days, p.lop_days,
       s.basic_salary, s.hra, s.special_allowance, s.other_allowance,
       s.basic_salary + s.hra + s.special_allowance + s.other_allowance                AS gross_structure,
       s.basic_salary + s.hra + s.special_allowance + s.other_allowance - p.gross_salary AS loss_of_pay_amount,
       p.gross_salary                                       AS earned_gross,
       p.pf_deduction, p.tax_deduction, p.other_deduction   AS professional_tax,
       p.tax_deduction + p.pf_deduction + p.other_deduction AS total_deductions,
       p.net_salary, p.payment_status, p.payment_date
  FROM Payroll p
  JOIN Employee   e ON e.employee_id   = p.employee_id
  JOIN Department d ON d.department_id = e.department_id
  JOIN Salary     s ON s.salary_id     = p.salary_id
 WHERE p.employee_id = @slip_employee
   AND p.pay_year    = @rep_year
   AND p.pay_month   = @rep_month;

-- ---------------------------------------------------------------------
-- REPORT 3: Employee late-marks report (check-in after 09:30)
-- ---------------------------------------------------------------------
SELECT e.employee_code,
       CONCAT(e.first_name, ' ', e.last_name)                       AS employee,
       d.department_name,
       COUNT(*)                                                     AS late_marks,
       ROUND(100 * COUNT(*) / (SELECT COUNT(*) FROM Attendance x
                                WHERE x.employee_id = e.employee_id
                                  AND x.attendance_date BETWEEN @range_from AND @range_to
                                  AND x.status IN ('Present', 'Half Day')), 1) AS late_pct_of_days,
       TIME_FORMAT(SEC_TO_TIME(AVG(TIME_TO_SEC(a.check_in_time))), '%H:%i') AS avg_late_checkin,
       MAX(TIME_TO_SEC(a.check_in_time) - TIME_TO_SEC('09:30:00')) DIV 60   AS worst_late_minutes,
       MAX(a.attendance_date)                                       AS last_late_date
  FROM Attendance a
  JOIN Employee   e ON e.employee_id   = a.employee_id
  JOIN Department d ON d.department_id = e.department_id
 WHERE a.is_late = 1
   AND a.attendance_date BETWEEN @range_from AND @range_to
 GROUP BY e.employee_id, e.employee_code, e.first_name, e.last_name, d.department_name
HAVING COUNT(*) >= @late_min_count
 ORDER BY late_marks DESC, e.employee_code;

-- ---------------------------------------------------------------------
-- REPORT 4: Department-wise salary expenditure for one month
-- ---------------------------------------------------------------------
SELECT IF(GROUPING(d.department_name) = 1, 'TOTAL', d.department_name) AS department,
       COUNT(*)                          AS employees_paid,
       SUM(p.gross_salary)               AS total_gross,
       SUM(p.tax_deduction)              AS total_tax,
       SUM(p.pf_deduction)               AS total_pf,
       SUM(p.other_deduction)            AS total_prof_tax,
       SUM(p.net_salary)                 AS total_net,
       ROUND(AVG(p.net_salary), 2)       AS avg_net,
       ROUND(100 * SUM(p.net_salary) /
             (SELECT SUM(net_salary) FROM Payroll
               WHERE pay_year = @rep_year AND pay_month = @rep_month), 1) AS pct_of_company_net
  FROM Payroll p
  JOIN Employee   e ON e.employee_id   = p.employee_id
  JOIN Department d ON d.department_id = e.department_id
 WHERE p.pay_year = @rep_year AND p.pay_month = @rep_month
 GROUP BY d.department_name WITH ROLLUP;

-- ---------------------------------------------------------------------
-- REPORT 5: Monthly payroll summary for a year (with month-on-month change)
-- ---------------------------------------------------------------------
SELECT DATE_FORMAT(STR_TO_DATE(CONCAT(p.pay_year, '-', p.pay_month, '-01'), '%Y-%m-%d'), '%b %Y') AS pay_period,
       COUNT(*)                                              AS payslips,
       SUM(p.gross_salary)                                   AS total_gross,
       SUM(p.tax_deduction + p.pf_deduction + p.other_deduction) AS total_deductions,
       SUM(p.net_salary)                                     AS total_net,
       SUM(CASE WHEN p.payment_status = 'Paid' THEN p.net_salary ELSE 0 END)      AS net_paid,
       SUM(CASE WHEN p.payment_status = 'Generated' THEN p.net_salary ELSE 0 END) AS net_pending,
       ROUND(SUM(p.lop_days), 1)                             AS total_lop_days,
       ROUND(100 * (SUM(p.net_salary) - LAG(SUM(p.net_salary)) OVER (ORDER BY p.pay_month))
             / LAG(SUM(p.net_salary)) OVER (ORDER BY p.pay_month), 2) AS net_change_pct
  FROM Payroll p
 WHERE p.pay_year = @rep_year
 GROUP BY p.pay_year, p.pay_month
HAVING COUNT(*) > 0
 ORDER BY p.pay_month;

-- ---------------------------------------------------------------------
-- REPORT 6: Leave utilization (approved + pending days vs yearly quota)
-- ---------------------------------------------------------------------
SELECT e.employee_code,
       CONCAT(e.first_name, ' ', e.last_name)                          AS employee,
       l.leave_type,
       SUM(CASE WHEN l.status = 'Approved' THEN l.total_days ELSE 0 END) AS used_days,
       SUM(CASE WHEN l.status = 'Pending'  THEN l.total_days ELSE 0 END) AS pending_days,
       Get_Leave_Quota(l.leave_type)                                   AS yearly_quota,
       Get_Leave_Quota(l.leave_type)
         - SUM(CASE WHEN l.status = 'Approved' THEN l.total_days ELSE 0 END) AS remaining,
       ROUND(100 * SUM(CASE WHEN l.status = 'Approved' THEN l.total_days ELSE 0 END)
             / Get_Leave_Quota(l.leave_type), 1)                       AS utilization_pct
  FROM Leave_Request l
  JOIN Employee e ON e.employee_id = l.employee_id
 WHERE l.start_date >= MAKEDATE(@rep_year, 1)
   AND l.start_date <  MAKEDATE(@rep_year + 1, 1)
   AND l.status IN ('Approved', 'Pending')
 GROUP BY e.employee_id, e.employee_code, e.first_name, e.last_name, l.leave_type
HAVING used_days > 0 OR pending_days > 0
 ORDER BY used_days DESC, e.employee_code;

-- ---------------------------------------------------------------------
-- REPORT 7: Employee attendance percentage (Aug, Sep, Oct 2026) with department rank
-- ---------------------------------------------------------------------
SELECT t.employee_code, t.employee, t.department_name,
       t.aug_pct, t.sep_pct, t.oct_pct,
       ROUND((t.aug_pct + t.sep_pct + t.oct_pct) / 3, 2)                       AS avg_pct,
       CASE WHEN (t.aug_pct + t.sep_pct + t.oct_pct) / 3 >= 95 THEN 'Excellent'
            WHEN (t.aug_pct + t.sep_pct + t.oct_pct) / 3 >= 90 THEN 'Good'
            WHEN (t.aug_pct + t.sep_pct + t.oct_pct) / 3 >= 80 THEN 'Needs improvement'
            ELSE 'Critical' END                                                AS rating,
       RANK() OVER (PARTITION BY t.department_name
                    ORDER BY (t.aug_pct + t.sep_pct + t.oct_pct) DESC)         AS rank_in_department
  FROM (SELECT e.employee_code, CONCAT(e.first_name, ' ', e.last_name) AS employee, d.department_name,
               Calculate_Attendance_Percentage(e.employee_id, 8, 2026)  AS aug_pct,
               Calculate_Attendance_Percentage(e.employee_id, 9, 2026)  AS sep_pct,
               Calculate_Attendance_Percentage(e.employee_id, 10, 2026) AS oct_pct
          FROM Employee e JOIN Department d ON d.department_id = e.department_id
         WHERE e.date_of_joining <= '2026-08-01') t
 ORDER BY t.department_name, rank_in_department;

-- ---------------------------------------------------------------------
-- REPORT 8: Employees with excessive absences (>= threshold absence days in a month)
--           Absent = 1 day, Half Day = 0.5 day
-- ---------------------------------------------------------------------
SELECT e.employee_code,
       CONCAT(e.first_name, ' ', e.last_name)                       AS employee,
       d.department_name,
       DATE_FORMAT(a.attendance_date, '%b %Y')                      AS month_label,
       SUM(a.status = 'Absent')                                     AS absent_days,
       SUM(a.status = 'Half Day')                                   AS half_days,
       SUM(a.status = 'Absent') + 0.5 * SUM(a.status = 'Half Day')  AS absence_days,
       (SELECT ROUND(AVG(m.absence), 2)
          FROM (SELECT SUM(x.status = 'Absent') + 0.5 * SUM(x.status = 'Half Day') AS absence
                  FROM Attendance x
                 WHERE x.attendance_date BETWEEN @range_from AND @range_to
                 GROUP BY x.employee_id, YEAR(x.attendance_date), MONTH(x.attendance_date)) m) AS company_avg_absence
  FROM Attendance a
  JOIN Employee   e ON e.employee_id   = a.employee_id
  JOIN Department d ON d.department_id = e.department_id
 WHERE a.attendance_date BETWEEN @range_from AND @range_to
   AND a.status IN ('Absent', 'Half Day')
 GROUP BY e.employee_id, e.employee_code, e.first_name, e.last_name, d.department_name,
          YEAR(a.attendance_date), MONTH(a.attendance_date), DATE_FORMAT(a.attendance_date, '%b %Y')
HAVING absence_days >= @absence_threshold
 ORDER BY absence_days DESC, e.employee_code, MIN(a.attendance_date);
