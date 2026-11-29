-- =====================================================================
-- SmartPay Phase 2: triggers.sql   (run AFTER schema.sql, functions.sql, procedures.sql)
-- Needs a MySQL account with TRIGGER privilege (root is fine).
-- =====================================================================
USE smartpay;

DROP TRIGGER IF EXISTS trg_attendance_prevent_duplicate_bi;
DROP TRIGGER IF EXISTS trg_attendance_prevent_duplicate_bu;
DROP TRIGGER IF EXISTS trg_attendance_validate_times_bi;
DROP TRIGGER IF EXISTS trg_attendance_validate_times_bu;
DROP TRIGGER IF EXISTS trg_leave_reject_overlap_bi;
DROP TRIGGER IF EXISTS trg_leave_reject_overlap_bu;
DROP TRIGGER IF EXISTS trg_salary_prevent_negative_bi;
DROP TRIGGER IF EXISTS trg_salary_prevent_negative_bu;
DROP TRIGGER IF EXISTS trg_payroll_validate_bi;
DROP TRIGGER IF EXISTS trg_payroll_validate_bu;
DROP TRIGGER IF EXISTS trg_employee_no_self_manager_bi;
DROP TRIGGER IF EXISTS trg_employee_no_self_manager_bu;
DROP PROCEDURE IF EXISTS sp_check_attendance_times;
DROP PROCEDURE IF EXISTS sp_check_leave_overlap;
DROP PROCEDURE IF EXISTS sp_check_payroll_values;

DELIMITER $$

-- ---------------------------------------------------------------------
-- Internal helper routines (shared by the INSERT and UPDATE triggers)
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_check_attendance_times(
    IN p_employee_id INT UNSIGNED, IN p_date DATE,
    IN p_in TIME, IN p_out TIME, IN p_status VARCHAR(10))
READS SQL DATA
BEGIN
    DECLARE v_join DATE;
    DECLARE v_exit DATE;

    IF p_out IS NOT NULL AND p_in IS NULL THEN
        SIGNAL SQLSTATE '22007' SET MESSAGE_TEXT = 'Check-out requires a check-in time';
    END IF;
    IF p_in IS NOT NULL AND p_out IS NOT NULL AND p_out <= p_in THEN
        SIGNAL SQLSTATE '22007' SET MESSAGE_TEXT = 'Check-out time must be later than check-in time';
    END IF;
    IF p_status IN ('Present', 'Half Day') AND p_in IS NULL THEN
        SIGNAL SQLSTATE '22007' SET MESSAGE_TEXT = 'Present / Half Day attendance requires a check-in time';
    END IF;
    IF p_status NOT IN ('Present', 'Half Day') AND (p_in IS NOT NULL OR p_out IS NOT NULL) THEN
        SIGNAL SQLSTATE '22007' SET MESSAGE_TEXT = 'Absent, On Leave and Holiday records cannot have check-in/out times';
    END IF;
    IF p_date > CURDATE() AND p_status IN ('Present', 'Half Day', 'Absent') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Attendance cannot be marked for a future date';
    END IF;

    SELECT date_of_joining, date_of_exit INTO v_join, v_exit
      FROM Employee WHERE employee_id = p_employee_id;
    IF p_date < v_join THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Attendance date is before the employee joining date';
    END IF;
    IF v_exit IS NOT NULL AND p_date > v_exit THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Attendance date is after the employee exit date';
    END IF;
END$$

CREATE PROCEDURE sp_check_leave_overlap(
    IN p_leave_id INT UNSIGNED, IN p_employee_id INT UNSIGNED,
    IN p_start DATE, IN p_end DATE, IN p_status VARCHAR(10))
READS SQL DATA
BEGIN
    IF p_status IN ('Pending', 'Approved') AND EXISTS (
           SELECT 1 FROM Leave_Request
            WHERE employee_id = p_employee_id
              AND status IN ('Pending', 'Approved')
              AND leave_id <> COALESCE(p_leave_id, 0)
              AND start_date <= p_end AND end_date >= p_start) THEN
        SIGNAL SQLSTATE '45000'
           SET MESSAGE_TEXT = 'Leave dates overlap with an existing pending or approved leave';
    END IF;
END$$

CREATE PROCEDURE sp_check_payroll_values(
    IN p_employee_id INT UNSIGNED, IN p_salary_id INT UNSIGNED,
    IN p_month TINYINT UNSIGNED, IN p_year SMALLINT UNSIGNED,
    IN p_gross DECIMAL(12,2), IN p_tax DECIMAL(12,2),
    IN p_pf DECIMAL(12,2), IN p_other DECIMAL(12,2))
READS SQL DATA
BEGIN
    DECLARE v_first DATE;
    DECLARE v_last  DATE;
    DECLARE v_join  DATE;

    IF p_month NOT BETWEEN 1 AND 12 OR p_year NOT BETWEEN 2000 AND 2100 THEN
        SIGNAL SQLSTATE '22003' SET MESSAGE_TEXT = 'Invalid payroll month or year';
    END IF;
    IF p_gross < 0 OR p_tax < 0 OR p_pf < 0 OR p_other < 0 THEN
        SIGNAL SQLSTATE '22003' SET MESSAGE_TEXT = 'Payroll amounts cannot be negative';
    END IF;
    IF p_gross < p_tax + p_pf + p_other THEN
        SIGNAL SQLSTATE '22003' SET MESSAGE_TEXT = 'Total deductions cannot exceed gross salary';
    END IF;

    SET v_first = DATE_ADD(MAKEDATE(p_year, 1), INTERVAL (p_month - 1) MONTH);
    SET v_last  = LAST_DAY(v_first);
    IF v_first > CURDATE() THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Payroll cannot be created for a future month';
    END IF;

    SELECT date_of_joining INTO v_join FROM Employee WHERE employee_id = p_employee_id;
    IF v_join > v_last THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Employee had not joined in this payroll month';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM Salary
                    WHERE salary_id = p_salary_id AND employee_id = p_employee_id
                      AND effective_from <= v_last
                      AND (effective_to IS NULL OR effective_to >= v_first)) THEN
        SIGNAL SQLSTATE '45000'
           SET MESSAGE_TEXT = 'Salary structure does not belong to this employee or is not valid for the month';
    END IF;
END$$

-- ---------------------------------------------------------------------
-- Trigger 1: prevent duplicate attendance (friendly error before the UNIQUE key)
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_attendance_prevent_duplicate_bi
BEFORE INSERT ON Attendance FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1 FROM Attendance
                WHERE employee_id = NEW.employee_id AND attendance_date = NEW.attendance_date) THEN
        SIGNAL SQLSTATE '23000'
           SET MESSAGE_TEXT = 'Duplicate attendance: a record already exists for this employee and date';
    END IF;
END$$

CREATE TRIGGER trg_attendance_prevent_duplicate_bu
BEFORE UPDATE ON Attendance FOR EACH ROW
BEGIN
    IF (NEW.employee_id <> OLD.employee_id OR NEW.attendance_date <> OLD.attendance_date)
       AND EXISTS (SELECT 1 FROM Attendance
                    WHERE employee_id = NEW.employee_id AND attendance_date = NEW.attendance_date
                      AND attendance_id <> OLD.attendance_id) THEN
        SIGNAL SQLSTATE '23000'
           SET MESSAGE_TEXT = 'Duplicate attendance: a record already exists for this employee and date';
    END IF;
END$$

-- ---------------------------------------------------------------------
-- Trigger 2: validate check-in / check-out times
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_attendance_validate_times_bi
BEFORE INSERT ON Attendance FOR EACH ROW
BEGIN
    CALL sp_check_attendance_times(NEW.employee_id, NEW.attendance_date,
                                   NEW.check_in_time, NEW.check_out_time, NEW.status);
END$$

CREATE TRIGGER trg_attendance_validate_times_bu
BEFORE UPDATE ON Attendance FOR EACH ROW
BEGIN
    CALL sp_check_attendance_times(NEW.employee_id, NEW.attendance_date,
                                   NEW.check_in_time, NEW.check_out_time, NEW.status);
END$$

-- ---------------------------------------------------------------------
-- Trigger 3: reject overlapping leave dates
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_leave_reject_overlap_bi
BEFORE INSERT ON Leave_Request FOR EACH ROW
BEGIN
    CALL sp_check_leave_overlap(NULL, NEW.employee_id, NEW.start_date, NEW.end_date, NEW.status);
END$$

CREATE TRIGGER trg_leave_reject_overlap_bu
BEFORE UPDATE ON Leave_Request FOR EACH ROW
BEGIN
    CALL sp_check_leave_overlap(OLD.leave_id, NEW.employee_id, NEW.start_date, NEW.end_date, NEW.status);
END$$

-- ---------------------------------------------------------------------
-- Trigger 4: prevent negative salary
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_salary_prevent_negative_bi
BEFORE INSERT ON Salary FOR EACH ROW
BEGIN
    IF NEW.basic_salary <= 0 OR NEW.hra < 0 OR NEW.special_allowance < 0 OR NEW.other_allowance < 0 THEN
        SIGNAL SQLSTATE '22003'
           SET MESSAGE_TEXT = 'Salary components cannot be negative and basic salary must be greater than zero';
    END IF;
END$$

CREATE TRIGGER trg_salary_prevent_negative_bu
BEFORE UPDATE ON Salary FOR EACH ROW
BEGIN
    IF NEW.basic_salary <= 0 OR NEW.hra < 0 OR NEW.special_allowance < 0 OR NEW.other_allowance < 0 THEN
        SIGNAL SQLSTATE '22003'
           SET MESSAGE_TEXT = 'Salary components cannot be negative and basic salary must be greater than zero';
    END IF;
END$$

-- ---------------------------------------------------------------------
-- Trigger 5: validate payroll values (and freeze paid payroll)
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_payroll_validate_bi
BEFORE INSERT ON Payroll FOR EACH ROW
BEGIN
    CALL sp_check_payroll_values(NEW.employee_id, NEW.salary_id, NEW.pay_month, NEW.pay_year,
                                 NEW.gross_salary, NEW.tax_deduction, NEW.pf_deduction, NEW.other_deduction);
END$$

CREATE TRIGGER trg_payroll_validate_bu
BEFORE UPDATE ON Payroll FOR EACH ROW
BEGIN
    IF OLD.payment_status = 'Paid'
       AND (NEW.employee_id <> OLD.employee_id OR NEW.salary_id <> OLD.salary_id
            OR NEW.pay_month <> OLD.pay_month OR NEW.pay_year <> OLD.pay_year
            OR NEW.gross_salary <> OLD.gross_salary OR NEW.tax_deduction <> OLD.tax_deduction
            OR NEW.pf_deduction <> OLD.pf_deduction OR NEW.other_deduction <> OLD.other_deduction
            OR NEW.payment_status <> OLD.payment_status) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Paid payroll records cannot be modified';
    END IF;
    CALL sp_check_payroll_values(NEW.employee_id, NEW.salary_id, NEW.pay_month, NEW.pay_year,
                                 NEW.gross_salary, NEW.tax_deduction, NEW.pf_deduction, NEW.other_deduction);
END$$

-- ---------------------------------------------------------------------
-- Extra trigger (promised in Phase 1): an employee cannot be their own manager
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_employee_no_self_manager_bi
BEFORE INSERT ON Employee FOR EACH ROW
BEGIN
    IF NEW.manager_id IS NOT NULL AND NEW.employee_id <> 0 AND NEW.manager_id = NEW.employee_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'An employee cannot be their own manager';
    END IF;
END$$

CREATE TRIGGER trg_employee_no_self_manager_bu
BEFORE UPDATE ON Employee FOR EACH ROW
BEGIN
    IF NEW.manager_id IS NOT NULL AND NEW.manager_id = NEW.employee_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'An employee cannot be their own manager';
    END IF;
END$$

DELIMITER ;
