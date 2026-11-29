-- =====================================================================
-- SmartPay Phase 2: procedures.sql   (run AFTER schema.sql and functions.sql)
-- =====================================================================
USE smartpay;
DROP PROCEDURE IF EXISTS Calculate_Gross_Salary;
DROP PROCEDURE IF EXISTS Calculate_Tax;
DROP PROCEDURE IF EXISTS Generate_Payroll;
DROP PROCEDURE IF EXISTS Approve_Leave;
DROP PROCEDURE IF EXISTS Update_Salary;

DELIMITER $$

-- ---------------------------------------------------------------------
-- 1. Calculate_Gross_Salary: attendance counts + earned gross for a month
-- ---------------------------------------------------------------------
CREATE PROCEDURE Calculate_Gross_Salary(
    IN  p_employee_id     INT UNSIGNED,
    IN  p_month           TINYINT,
    IN  p_year            SMALLINT,
    OUT p_salary_id       INT UNSIGNED,
    OUT p_working_days    INT,
    OUT p_days_present    DECIMAL(4,1),
    OUT p_paid_leave_days DECIMAL(4,1),
    OUT p_lop_days        DECIMAL(4,1),
    OUT p_full_gross      DECIMAL(12,2),
    OUT p_gross_salary    DECIMAL(12,2),
    OUT p_earned_basic    DECIMAL(12,2))
READS SQL DATA
BEGIN
    DECLARE v_start    DATE;
    DECLARE v_end      DATE;
    DECLARE v_holidays INT DEFAULT 0;
    DECLARE v_basic    DECIMAL(12,2);
    DECLARE v_payable  DECIMAL(6,1);

    SET p_salary_id = NULL;
    IF p_month IS NULL OR p_year IS NULL
       OR p_month NOT BETWEEN 1 AND 12 OR p_year NOT BETWEEN 2000 AND 2100 THEN
        SIGNAL SQLSTATE '22003' SET MESSAGE_TEXT = 'Invalid month or year';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM Employee WHERE employee_id = p_employee_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Employee not found';
    END IF;

    SET v_start = DATE_ADD(MAKEDATE(p_year, 1), INTERVAL (p_month - 1) MONTH);
    SET v_end   = LAST_DAY(v_start);

    -- salary structure in force on the last day of the month
    SELECT salary_id, basic_salary, basic_salary + hra + special_allowance + other_allowance
      INTO p_salary_id, v_basic, p_full_gross
      FROM Salary
     WHERE employee_id = p_employee_id
       AND effective_from <= v_end
       AND (effective_to IS NULL OR effective_to >= v_end)
     LIMIT 1;
    IF p_salary_id IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No salary structure in force for this employee and month';
    END IF;

    SELECT COALESCE(SUM(a.status = 'Present'), 0) + 0.5 * COALESCE(SUM(a.status = 'Half Day'), 0),
           COALESCE(SUM(a.status = 'Holiday'), 0),
           COALESCE(SUM(a.status = 'On Leave'
                        AND (l.leave_type IS NULL OR l.leave_type <> 'Unpaid')), 0)
      INTO p_days_present, v_holidays, p_paid_leave_days
      FROM Attendance a
      LEFT JOIN Leave_Request l ON l.leave_id = a.leave_id
     WHERE a.employee_id = p_employee_id
       AND a.attendance_date BETWEEN v_start AND v_end
       AND WEEKDAY(a.attendance_date) < 5;

    SET p_working_days = Get_Weekdays_In_Month(p_month, p_year) - v_holidays;
    IF p_working_days <= 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No working days in this month';
    END IF;

    -- days with no record or marked Absent / unpaid leave are loss-of-pay
    SET p_lop_days     = GREATEST(p_working_days - p_days_present - p_paid_leave_days, 0);
    SET v_payable      = p_working_days - p_lop_days;
    SET p_gross_salary = ROUND(p_full_gross * v_payable / p_working_days, 2);
    SET p_earned_basic = ROUND(v_basic      * v_payable / p_working_days, 2);
END$$

-- ---------------------------------------------------------------------
-- 2. Calculate_Tax: monthly income tax on a full-month gross (simplified slabs)
--    Annual taxable = gross*12 - 75,000 standard deduction; 4% cess; no rebate.
-- ---------------------------------------------------------------------
CREATE PROCEDURE Calculate_Tax(
    IN  p_monthly_gross DECIMAL(12,2),
    OUT p_monthly_tax   DECIMAL(12,2))
DETERMINISTIC NO SQL
BEGIN
    DECLARE v_taxable DECIMAL(14,2);
    DECLARE v_tax     DECIMAL(14,2);

    IF p_monthly_gross IS NULL OR p_monthly_gross < 0 THEN
        SIGNAL SQLSTATE '22003' SET MESSAGE_TEXT = 'Gross salary must be zero or positive';
    END IF;

    SET v_taxable = GREATEST(p_monthly_gross * 12 - 75000, 0);
    SET v_tax = 0.05 * GREATEST(LEAST(v_taxable,  800000) - 400000, 0)
              + 0.10 * GREATEST(LEAST(v_taxable, 1200000) - 800000, 0)
              + 0.15 * GREATEST(LEAST(v_taxable, 1600000) - 1200000, 0)
              + 0.20 * GREATEST(LEAST(v_taxable, 2000000) - 1600000, 0)
              + 0.25 * GREATEST(LEAST(v_taxable, 2400000) - 2000000, 0)
              + 0.30 * GREATEST(v_taxable - 2400000, 0);
    SET p_monthly_tax = ROUND(v_tax * 1.04 / 12, 2);
END$$

-- ---------------------------------------------------------------------
-- 3. Generate_Payroll: atomic monthly payroll for all eligible employees
-- ---------------------------------------------------------------------
CREATE PROCEDURE Generate_Payroll(
    IN  p_month        TINYINT,
    IN  p_year         SMALLINT,
    IN  p_generated_by INT UNSIGNED,
    OUT p_created      INT,
    OUT p_skipped      INT)
MODIFIES SQL DATA
BEGIN
    DECLARE v_done      TINYINT DEFAULT 0;
    DECLARE v_emp       INT UNSIGNED;
    DECLARE v_start     DATE;
    DECLARE v_end       DATE;
    DECLARE v_salary_id INT UNSIGNED;
    DECLARE v_wd        INT;
    DECLARE v_present   DECIMAL(4,1);
    DECLARE v_paid      DECIMAL(4,1);
    DECLARE v_lop       DECIMAL(4,1);
    DECLARE v_full      DECIMAL(12,2);
    DECLARE v_gross     DECIMAL(12,2);
    DECLARE v_ebasic    DECIMAL(12,2);
    DECLARE v_tax_full  DECIMAL(12,2);
    DECLARE v_tax       DECIMAL(12,2);
    DECLARE v_pf_pct    DECIMAL(5,2);
    DECLARE v_pf        DECIMAL(12,2);
    DECLARE v_other     DECIMAL(12,2);

    DECLARE cur CURSOR FOR
        SELECT employee_id FROM Employee
         WHERE date_of_joining <= v_end
           AND (date_of_exit IS NULL OR date_of_exit >= v_start)
         ORDER BY employee_id;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done = 1;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;          -- undo every payroll row of this run
        RESIGNAL;          -- re-raise the original SQLSTATE / message
    END;

    SET p_created = 0, p_skipped = 0;

    IF NOT EXISTS (SELECT 1 FROM User_Login
                    WHERE user_id = p_generated_by AND role = 'HR_ADMIN' AND is_active = 1) THEN
        SIGNAL SQLSTATE '28000' SET MESSAGE_TEXT = 'Only an active HR_ADMIN user can generate payroll';
    END IF;
    IF p_month IS NULL OR p_year IS NULL
       OR p_month NOT BETWEEN 1 AND 12 OR p_year NOT BETWEEN 2000 AND 2100 THEN
        SIGNAL SQLSTATE '22003' SET MESSAGE_TEXT = 'Invalid month or year';
    END IF;

    SET v_start = DATE_ADD(MAKEDATE(p_year, 1), INTERVAL (p_month - 1) MONTH);
    SET v_end   = LAST_DAY(v_start);
    IF v_end >= CURDATE() THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Payroll can be generated only after the month has ended';
    END IF;

    START TRANSACTION;
    OPEN cur;
    emp_loop: LOOP
        FETCH cur INTO v_emp;
        IF v_done = 1 THEN LEAVE emp_loop; END IF;

        IF EXISTS (SELECT 1 FROM Payroll
                    WHERE employee_id = v_emp AND pay_month = p_month AND pay_year = p_year) THEN
            SET p_skipped = p_skipped + 1;          -- never create a duplicate
        ELSE
            CALL Calculate_Gross_Salary(v_emp, p_month, p_year, v_salary_id, v_wd,
                                        v_present, v_paid, v_lop, v_full, v_gross, v_ebasic);
            CALL Calculate_Tax(v_full, v_tax_full);
            SET v_tax = ROUND(v_tax_full * (v_wd - v_lop) / v_wd, 2);     -- pro-rated for LOP

            SELECT pf_percent INTO v_pf_pct FROM Salary WHERE salary_id = v_salary_id;
            SET v_pf    = ROUND(v_ebasic * v_pf_pct / 100, 2);
            SET v_other = LEAST(200.00, GREATEST(v_gross - v_tax - v_pf, 0));  -- flat professional tax

            INSERT INTO Payroll (employee_id, salary_id, pay_month, pay_year, total_working_days,
                                 days_present, paid_leave_days, lop_days, gross_salary,
                                 tax_deduction, pf_deduction, other_deduction, generated_by)
            VALUES (v_emp, v_salary_id, p_month, p_year, v_wd,
                    v_present, v_paid, v_lop, v_gross,
                    v_tax, v_pf, v_other, p_generated_by);
            SET p_created = p_created + 1;
        END IF;
    END LOOP;
    CLOSE cur;
    COMMIT;
END$$

-- ---------------------------------------------------------------------
-- 4. Approve_Leave: approve or reject a pending leave request
-- ---------------------------------------------------------------------
CREATE PROCEDURE Approve_Leave(
    IN p_leave_id         INT UNSIGNED,
    IN p_reviewer_user_id INT UNSIGNED,
    IN p_decision         VARCHAR(10),
    IN p_remarks          VARCHAR(255))
MODIFIES SQL DATA
BEGIN
    DECLARE v_reviewer_emp INT UNSIGNED DEFAULT NULL;
    DECLARE v_emp    INT UNSIGNED DEFAULT NULL;
    DECLARE v_status VARCHAR(10)  DEFAULT NULL;
    DECLARE v_type   VARCHAR(10)  DEFAULT NULL;
    DECLARE v_start  DATE;
    DECLARE v_end    DATE;
    DECLARE v_days   INT;
    DECLARE v_quota  INT;
    DECLARE v_used   INT DEFAULT 0;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    SELECT employee_id INTO v_reviewer_emp FROM User_Login
     WHERE user_id = p_reviewer_user_id AND role = 'HR_ADMIN' AND is_active = 1;
    IF v_reviewer_emp IS NULL THEN
        SIGNAL SQLSTATE '28000' SET MESSAGE_TEXT = 'Only an active HR_ADMIN user can review leave requests';
    END IF;
    IF p_decision IS NULL OR p_decision NOT IN ('Approved', 'Rejected') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Decision must be Approved or Rejected';
    END IF;

    START TRANSACTION;
    SELECT employee_id, status, leave_type, start_date, end_date, total_days
      INTO v_emp, v_status, v_type, v_start, v_end, v_days
      FROM Leave_Request WHERE leave_id = p_leave_id FOR UPDATE;

    IF v_status IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Leave request not found';
    END IF;
    IF v_status <> 'Pending' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only pending leave requests can be reviewed';
    END IF;
    IF v_emp = v_reviewer_emp THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'HR cannot review their own leave request';
    END IF;

    IF p_decision = 'Approved' THEN
        SET v_quota = Get_Leave_Quota(v_type);
        IF v_quota IS NOT NULL THEN
            SELECT COALESCE(SUM(total_days), 0) INTO v_used
              FROM Leave_Request
             WHERE employee_id = v_emp AND leave_type = v_type AND status = 'Approved'
               AND YEAR(start_date) = YEAR(v_start);
            IF v_used + v_days > v_quota THEN
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Yearly leave quota exceeded for this leave type';
            END IF;
        END IF;
    END IF;

    UPDATE Leave_Request
       SET status = p_decision, reviewed_by = p_reviewer_user_id,
           reviewed_on = NOW(), review_remarks = p_remarks
     WHERE leave_id = p_leave_id;

    IF p_decision = 'Approved' THEN
        -- convert existing Absent days, then add rows for weekdays that have no record
        UPDATE Attendance
           SET status = 'On Leave', leave_id = p_leave_id,
               recorded_by = p_reviewer_user_id, remarks = 'Approved leave'
         WHERE employee_id = v_emp AND attendance_date BETWEEN v_start AND v_end
           AND status = 'Absent';

        INSERT INTO Attendance (employee_id, attendance_date, status, leave_id, remarks, recorded_by)
        WITH RECURSIVE d AS (
            SELECT v_start AS dt
            UNION ALL
            SELECT DATE_ADD(dt, INTERVAL 1 DAY) FROM d WHERE dt < v_end
        )
        SELECT v_emp, d.dt, 'On Leave', p_leave_id, 'Approved leave', p_reviewer_user_id
          FROM d
         WHERE WEEKDAY(d.dt) < 5
           AND NOT EXISTS (SELECT 1 FROM Attendance a
                            WHERE a.employee_id = v_emp AND a.attendance_date = d.dt);
    END IF;
    COMMIT;
END$$

-- ---------------------------------------------------------------------
-- 5. Update_Salary: new salary revision (history is kept, never overwritten)
-- ---------------------------------------------------------------------
CREATE PROCEDURE Update_Salary(
    IN p_employee_id    INT UNSIGNED,
    IN p_basic          DECIMAL(12,2),
    IN p_hra            DECIMAL(12,2),
    IN p_special        DECIMAL(12,2),
    IN p_other          DECIMAL(12,2),
    IN p_pf_percent     DECIMAL(5,2),
    IN p_effective_from DATE,
    IN p_reason         VARCHAR(100),
    IN p_user_id        INT UNSIGNED)
MODIFIES SQL DATA
BEGIN
    DECLARE v_emp_status VARCHAR(12) DEFAULT NULL;
    DECLARE v_cur_id     INT UNSIGNED DEFAULT NULL;
    DECLARE v_cur_from   DATE;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    IF NOT EXISTS (SELECT 1 FROM User_Login
                    WHERE user_id = p_user_id AND role = 'HR_ADMIN' AND is_active = 1) THEN
        SIGNAL SQLSTATE '28000' SET MESSAGE_TEXT = 'Only an active HR_ADMIN user can change salary structures';
    END IF;

    SELECT employment_status INTO v_emp_status FROM Employee WHERE employee_id = p_employee_id;
    IF v_emp_status IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Employee not found';
    END IF;
    IF v_emp_status <> 'Active' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot revise salary of an inactive employee';
    END IF;

    IF p_basic IS NULL OR p_basic <= 0 OR p_hra IS NULL OR p_hra < 0
       OR p_special IS NULL OR p_special < 0 OR p_other IS NULL OR p_other < 0 THEN
        SIGNAL SQLSTATE '22003' SET MESSAGE_TEXT = 'Salary components cannot be negative and basic salary must be greater than zero';
    END IF;
    IF p_pf_percent IS NULL OR p_pf_percent NOT BETWEEN 0 AND 100 THEN
        SIGNAL SQLSTATE '22003' SET MESSAGE_TEXT = 'PF percentage must be between 0 and 100';
    END IF;
    IF p_effective_from IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Effective date is required';
    END IF;

    -- no retroactive change into a month whose payroll already exists
    IF EXISTS (SELECT 1 FROM Payroll
                WHERE employee_id = p_employee_id
                  AND LAST_DAY(DATE_ADD(MAKEDATE(pay_year, 1), INTERVAL (pay_month - 1) MONTH)) >= p_effective_from) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Effective date falls in a month whose payroll is already generated';
    END IF;

    START TRANSACTION;
    SELECT salary_id, effective_from INTO v_cur_id, v_cur_from
      FROM Salary WHERE employee_id = p_employee_id AND effective_to IS NULL FOR UPDATE;

    IF v_cur_id IS NOT NULL THEN
        IF p_effective_from <= v_cur_from THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'New effective date must be after the current salary start date';
        END IF;
        UPDATE Salary SET effective_to = DATE_SUB(p_effective_from, INTERVAL 1 DAY)
         WHERE salary_id = v_cur_id;                      -- close the old row first
    END IF;

    INSERT INTO Salary (employee_id, basic_salary, hra, special_allowance, other_allowance,
                        pf_percent, effective_from, effective_to, revision_reason, created_by)
    VALUES (p_employee_id, p_basic, p_hra, p_special, p_other,
            p_pf_percent, p_effective_from, NULL, COALESCE(p_reason, 'Salary revision'), p_user_id);
    COMMIT;
END$$

DELIMITER ;
