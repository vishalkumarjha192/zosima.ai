-- =====================================================================
-- SmartPay Phase 4: security.sql   (run AFTER the Phase 1-3 files, as root)
-- 1) self-service + login procedures  2) roles  3) MySQL users  4) least-privilege grants
-- Change the three demo passwords below before any real deployment.
-- =====================================================================
USE smartpay;

DROP PROCEDURE IF EXISTS auth_get_login;
DROP PROCEDURE IF EXISTS auth_record_login;
DROP PROCEDURE IF EXISTS emp_get_profile;
DROP PROCEDURE IF EXISTS emp_get_attendance;
DROP PROCEDURE IF EXISTS emp_get_salary_slips;
DROP PROCEDURE IF EXISTS emp_get_salary_slip;
DROP PROCEDURE IF EXISTS emp_apply_leave;
DROP PROCEDURE IF EXISTS emp_get_leaves;
DROP PROCEDURE IF EXISTS emp_cancel_leave;
DROP PROCEDURE IF EXISTS emp_change_password;

DELIMITER $$

-- ---------------------------------------------------------------------
-- A. LOGIN procedures (used only by the smartpay_auth account)
--    Passwords are never compared inside MySQL: Flask verifies the stored PBKDF2 hash.
-- ---------------------------------------------------------------------
CREATE PROCEDURE auth_get_login(IN p_username VARCHAR(50))
READS SQL DATA SQL SECURITY DEFINER
BEGIN
    SELECT user_id, employee_id, username, password_hash, role, is_active,
           (failed_attempts >= 5) AS is_locked
      FROM User_Login
     WHERE username = p_username;
END$$

CREATE PROCEDURE auth_record_login(IN p_user_id INT UNSIGNED, IN p_success TINYINT)
MODIFIES SQL DATA SQL SECURITY DEFINER
BEGIN
    IF p_success = 1 THEN
        UPDATE User_Login SET failed_attempts = 0, last_login = NOW() WHERE user_id = p_user_id;
    ELSE
        UPDATE User_Login SET failed_attempts = LEAST(failed_attempts + 1, 250) WHERE user_id = p_user_id;
    END IF;
END$$

-- ---------------------------------------------------------------------
-- B. EMPLOYEE self-service procedures (the ONLY thing smartpay_emp may run).
--    None of them accepts an employee_id: the employee is always derived from the
--    authenticated user_id, so an employee cannot name another employee's records.
-- ---------------------------------------------------------------------
CREATE PROCEDURE emp_get_profile(IN p_user_id INT UNSIGNED)
READS SQL DATA SQL SECURITY DEFINER
BEGIN
    SELECT e.employee_code, e.first_name, e.last_name, e.email, e.phone, e.gender, e.date_of_birth,
           e.address, d.department_name, e.designation,
           CONCAT(m.first_name, ' ', m.last_name) AS manager_name,
           e.date_of_joining, e.employment_status, e.pan_number, e.bank_name,
           CONCAT('XXXXXX', RIGHT(e.bank_account_number, 4)) AS bank_account
      FROM User_Login u
      JOIN Employee   e ON e.employee_id   = u.employee_id
      JOIN Department d ON d.department_id = e.department_id
      LEFT JOIN Employee m ON m.employee_id = e.manager_id
     WHERE u.user_id = p_user_id AND u.is_active = 1;
END$$

CREATE PROCEDURE emp_get_attendance(IN p_user_id INT UNSIGNED, IN p_from DATE, IN p_to DATE)
READS SQL DATA SQL SECURITY DEFINER
BEGIN
    IF p_from IS NULL OR p_to IS NULL OR p_from > p_to OR DATEDIFF(p_to, p_from) > 366 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Invalid date range (max 366 days)';
    END IF;
    SELECT e.employee_code, a.attendance_date, a.status, a.check_in_time, a.check_out_time,
           a.work_hours, a.is_late, a.remarks
      FROM User_Login u
      JOIN Employee   e ON e.employee_id = u.employee_id
      JOIN Attendance a ON a.employee_id = e.employee_id
     WHERE u.user_id = p_user_id AND u.is_active = 1
       AND a.attendance_date BETWEEN p_from AND p_to
     ORDER BY a.attendance_date;
END$$

CREATE PROCEDURE emp_get_salary_slips(IN p_user_id INT UNSIGNED)
READS SQL DATA SQL SECURITY DEFINER
BEGIN
    SELECT e.employee_code, p.pay_year, p.pay_month, p.gross_salary,
           p.tax_deduction + p.pf_deduction + p.other_deduction AS total_deductions,
           p.net_salary, p.payment_status, p.payment_date, p.payment_mode
      FROM User_Login u
      JOIN Employee e ON e.employee_id = u.employee_id
      JOIN Payroll  p ON p.employee_id = e.employee_id
     WHERE u.user_id = p_user_id AND u.is_active = 1
     ORDER BY p.pay_year DESC, p.pay_month DESC;
END$$

CREATE PROCEDURE emp_get_salary_slip(IN p_user_id INT UNSIGNED, IN p_month TINYINT, IN p_year SMALLINT)
READS SQL DATA SQL SECURITY DEFINER
BEGIN
    SELECT p.payroll_id AS slip_no, e.employee_code,
           CONCAT(e.first_name, ' ', e.last_name) AS employee_name, e.designation, d.department_name,
           p.pay_month, p.pay_year, p.total_working_days, p.days_present, p.paid_leave_days, p.lop_days,
           s.basic_salary, s.hra, s.special_allowance, s.other_allowance,
           s.basic_salary + s.hra + s.special_allowance + s.other_allowance AS gross_structure,
           s.basic_salary + s.hra + s.special_allowance + s.other_allowance - p.gross_salary AS loss_of_pay_amount,
           p.gross_salary AS earned_gross, p.pf_deduction, p.tax_deduction,
           p.other_deduction AS professional_tax, p.net_salary, p.payment_status, p.payment_date
      FROM User_Login u
      JOIN Employee   e ON e.employee_id   = u.employee_id
      JOIN Department d ON d.department_id = e.department_id
      JOIN Payroll    p ON p.employee_id   = e.employee_id
      JOIN Salary     s ON s.salary_id     = p.salary_id
     WHERE u.user_id = p_user_id AND u.is_active = 1
       AND p.pay_month = p_month AND p.pay_year = p_year;
END$$

CREATE PROCEDURE emp_apply_leave(
    IN p_user_id INT UNSIGNED, IN p_leave_type VARCHAR(10),
    IN p_start DATE, IN p_end DATE, IN p_reason VARCHAR(255),
    OUT p_leave_id INT UNSIGNED)
MODIFIES SQL DATA SQL SECURITY DEFINER
BEGIN
    DECLARE v_emp INT UNSIGNED DEFAULT NULL;

    SELECT employee_id INTO v_emp FROM User_Login WHERE user_id = p_user_id AND is_active = 1;
    IF v_emp IS NULL THEN
        SIGNAL SQLSTATE '28000' SET MESSAGE_TEXT = 'Invalid or inactive user';
    END IF;
    IF p_start IS NULL OR p_end IS NULL OR p_end < p_start THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'End date must not be before start date';
    END IF;
    IF p_start < DATE_SUB(CURDATE(), INTERVAL 7 DAY) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Leave cannot start more than 7 days in the past';
    END IF;
    IF p_reason IS NULL OR CHAR_LENGTH(TRIM(p_reason)) = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'A reason is required';
    END IF;

    INSERT INTO Leave_Request (employee_id, leave_type, start_date, end_date, reason)
    VALUES (v_emp, p_leave_type, p_start, p_end, TRIM(p_reason));   -- overlap trigger runs here
    SET p_leave_id = LAST_INSERT_ID();
END$$

CREATE PROCEDURE emp_get_leaves(IN p_user_id INT UNSIGNED)
READS SQL DATA SQL SECURITY DEFINER
BEGIN
    SELECT l.leave_id, l.leave_type, l.start_date, l.end_date, l.total_days, l.reason, l.status,
           l.applied_on, l.reviewed_on, l.review_remarks
      FROM User_Login u
      JOIN Leave_Request l ON l.employee_id = u.employee_id
     WHERE u.user_id = p_user_id AND u.is_active = 1
     ORDER BY l.applied_on DESC;
END$$

CREATE PROCEDURE emp_cancel_leave(IN p_user_id INT UNSIGNED, IN p_leave_id INT UNSIGNED)
MODIFIES SQL DATA SQL SECURITY DEFINER
BEGIN
    DECLARE v_rows INT DEFAULT 0;
    UPDATE Leave_Request l
      JOIN User_Login u ON u.employee_id = l.employee_id
       SET l.status = 'Cancelled'
     WHERE l.leave_id = p_leave_id AND u.user_id = p_user_id AND u.is_active = 1
       AND l.status = 'Pending';
    SET v_rows = ROW_COUNT();
    IF v_rows = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only your own pending leave requests can be cancelled';
    END IF;
END$$

CREATE PROCEDURE emp_change_password(IN p_user_id INT UNSIGNED, IN p_new_hash VARCHAR(255))
MODIFIES SQL DATA SQL SECURITY DEFINER
BEGIN
    IF p_new_hash IS NULL OR CHAR_LENGTH(p_new_hash) < 60 THEN
        SIGNAL SQLSTATE '22003' SET MESSAGE_TEXT = 'Password must be stored as a hash';
    END IF;
    UPDATE User_Login SET password_hash = p_new_hash, failed_attempts = 0
     WHERE user_id = p_user_id AND is_active = 1;
    IF ROW_COUNT() = 0 THEN
        SIGNAL SQLSTATE '28000' SET MESSAGE_TEXT = 'Invalid or inactive user';
    END IF;
END$$

DELIMITER ;

-- ---------------------------------------------------------------------
-- C. ROLES
-- ---------------------------------------------------------------------
DROP ROLE IF EXISTS 'role_hr_admin', 'role_employee', 'role_auth';
CREATE ROLE 'role_hr_admin', 'role_employee', 'role_auth';

-- C1. role_auth: login only
GRANT EXECUTE ON PROCEDURE smartpay.auth_get_login    TO 'role_auth';
GRANT EXECUTE ON PROCEDURE smartpay.auth_record_login TO 'role_auth';

-- C2. role_employee: self-service procedures only, NO table privileges at all
GRANT EXECUTE ON PROCEDURE smartpay.emp_get_profile      TO 'role_employee';
GRANT EXECUTE ON PROCEDURE smartpay.emp_get_attendance   TO 'role_employee';
GRANT EXECUTE ON PROCEDURE smartpay.emp_get_salary_slips TO 'role_employee';
GRANT EXECUTE ON PROCEDURE smartpay.emp_get_salary_slip  TO 'role_employee';
GRANT EXECUTE ON PROCEDURE smartpay.emp_apply_leave      TO 'role_employee';
GRANT EXECUTE ON PROCEDURE smartpay.emp_get_leaves       TO 'role_employee';
GRANT EXECUTE ON PROCEDURE smartpay.emp_cancel_leave     TO 'role_employee';
GRANT EXECUTE ON PROCEDURE smartpay.emp_change_password  TO 'role_employee';

-- C3. role_hr_admin
--   read everything needed for reports (but never password hashes)
GRANT SELECT ON smartpay.Department    TO 'role_hr_admin';
GRANT SELECT ON smartpay.Employee      TO 'role_hr_admin';
GRANT SELECT ON smartpay.Attendance    TO 'role_hr_admin';
GRANT SELECT ON smartpay.Leave_Request TO 'role_hr_admin';
GRANT SELECT ON smartpay.Salary        TO 'role_hr_admin';
GRANT SELECT ON smartpay.Payroll       TO 'role_hr_admin';
GRANT SELECT (user_id, employee_id, username, role, is_active, failed_attempts, last_login, created_at, updated_at)
      ON smartpay.User_Login TO 'role_hr_admin';
--   employee, department and attendance management (no DELETE on people or attendance:
--   employees are deactivated via employment_status, never erased)
GRANT INSERT, UPDATE ON smartpay.Employee   TO 'role_hr_admin';
GRANT INSERT, UPDATE, DELETE ON smartpay.Department TO 'role_hr_admin';
GRANT INSERT, UPDATE ON smartpay.Attendance TO 'role_hr_admin';
--   login management: create accounts, change role / active flag / unlock / reset hash
GRANT INSERT (employee_id, username, password_hash, role) ON smartpay.User_Login TO 'role_hr_admin';
GRANT UPDATE (role, is_active, failed_attempts, password_hash) ON smartpay.User_Login TO 'role_hr_admin';
--   payroll: only the payment fields can be edited directly; creation is via Generate_Payroll
GRANT UPDATE (payment_status, payment_date, payment_mode) ON smartpay.Payroll TO 'role_hr_admin';
--   salary and leave changes ONLY through the validated procedures
GRANT EXECUTE ON PROCEDURE smartpay.Generate_Payroll       TO 'role_hr_admin';
GRANT EXECUTE ON PROCEDURE smartpay.Approve_Leave          TO 'role_hr_admin';
GRANT EXECUTE ON PROCEDURE smartpay.Update_Salary          TO 'role_hr_admin';
GRANT EXECUTE ON PROCEDURE smartpay.Calculate_Gross_Salary TO 'role_hr_admin';
GRANT EXECUTE ON PROCEDURE smartpay.Calculate_Tax          TO 'role_hr_admin';
GRANT EXECUTE ON FUNCTION  smartpay.Calculate_Attendance_Percentage TO 'role_hr_admin';
GRANT EXECUTE ON FUNCTION  smartpay.Get_Net_Salary         TO 'role_hr_admin';
GRANT EXECUTE ON FUNCTION  smartpay.Get_Weekdays_In_Month  TO 'role_hr_admin';
GRANT EXECUTE ON FUNCTION  smartpay.Get_Leave_Quota        TO 'role_hr_admin';

-- ---------------------------------------------------------------------
-- D. MySQL accounts used by Flask (one connection per purpose)
-- ---------------------------------------------------------------------
DROP USER IF EXISTS 'smartpay_auth'@'localhost', 'smartpay_hr'@'localhost', 'smartpay_emp'@'localhost';
CREATE USER 'smartpay_auth'@'localhost' IDENTIFIED BY 'Auth_Svc#2026c' WITH MAX_USER_CONNECTIONS 20;
CREATE USER 'smartpay_hr'@'localhost'   IDENTIFIED BY 'Hr_Svc#2026a'   WITH MAX_USER_CONNECTIONS 20;
CREATE USER 'smartpay_emp'@'localhost'  IDENTIFIED BY 'Emp_Svc#2026b'  WITH MAX_USER_CONNECTIONS 50;

GRANT 'role_auth'     TO 'smartpay_auth'@'localhost';
GRANT 'role_hr_admin' TO 'smartpay_hr'@'localhost';
GRANT 'role_employee' TO 'smartpay_emp'@'localhost';
SET DEFAULT ROLE ALL TO 'smartpay_auth'@'localhost', 'smartpay_hr'@'localhost', 'smartpay_emp'@'localhost';

FLUSH PRIVILEGES;
