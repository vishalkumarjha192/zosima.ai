-- =====================================================================
-- SmartPay Phase 2: functions.sql   (run AFTER schema.sql)
-- =====================================================================
USE smartpay;
DROP FUNCTION IF EXISTS Get_Weekdays_In_Month;
DROP FUNCTION IF EXISTS Get_Leave_Quota;
DROP FUNCTION IF EXISTS Calculate_Attendance_Percentage;
DROP FUNCTION IF EXISTS Get_Net_Salary;

DELIMITER $$

-- Helper: number of Mon-Fri days in a month
CREATE FUNCTION Get_Weekdays_In_Month(p_month TINYINT, p_year SMALLINT)
RETURNS INT
DETERMINISTIC NO SQL
BEGIN
    DECLARE v_day  DATE;
    DECLARE v_last DATE;
    DECLARE v_cnt  INT DEFAULT 0;

    IF p_month IS NULL OR p_year IS NULL
       OR p_month NOT BETWEEN 1 AND 12 OR p_year NOT BETWEEN 2000 AND 2100 THEN
        SIGNAL SQLSTATE '22003' SET MESSAGE_TEXT = 'Invalid month or year';
    END IF;

    SET v_day  = DATE_ADD(MAKEDATE(p_year, 1), INTERVAL (p_month - 1) MONTH);
    SET v_last = LAST_DAY(v_day);
    WHILE v_day <= v_last DO
        IF WEEKDAY(v_day) < 5 THEN SET v_cnt = v_cnt + 1; END IF;
        SET v_day = DATE_ADD(v_day, INTERVAL 1 DAY);
    END WHILE;
    RETURN v_cnt;
END$$

-- Helper: yearly leave quota (days). NULL = unlimited (Unpaid).
CREATE FUNCTION Get_Leave_Quota(p_leave_type VARCHAR(20))
RETURNS INT
DETERMINISTIC NO SQL
BEGIN
    RETURN CASE p_leave_type
        WHEN 'Casual'    THEN 12
        WHEN 'Sick'      THEN 10
        WHEN 'Earned'    THEN 15
        WHEN 'Maternity' THEN 182
        WHEN 'Paternity' THEN 15
        ELSE NULL
    END;
END$$

-- Attendance % = (Present + 0.5*Half Day) / (weekdays - holidays - approved-leave days) * 100
CREATE FUNCTION Calculate_Attendance_Percentage(
    p_employee_id INT UNSIGNED, p_month TINYINT, p_year SMALLINT)
RETURNS DECIMAL(5,2)
READS SQL DATA
BEGIN
    DECLARE v_start    DATE;
    DECLARE v_end      DATE;
    DECLARE v_attended DECIMAL(6,1) DEFAULT 0;
    DECLARE v_holidays INT DEFAULT 0;
    DECLARE v_leave    INT DEFAULT 0;
    DECLARE v_expected DECIMAL(6,1);

    IF p_month IS NULL OR p_year IS NULL
       OR p_month NOT BETWEEN 1 AND 12 OR p_year NOT BETWEEN 2000 AND 2100 THEN
        SIGNAL SQLSTATE '22003' SET MESSAGE_TEXT = 'Invalid month or year';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM Employee WHERE employee_id = p_employee_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Employee not found';
    END IF;

    SET v_start = DATE_ADD(MAKEDATE(p_year, 1), INTERVAL (p_month - 1) MONTH);
    SET v_end   = LAST_DAY(v_start);

    SELECT COALESCE(SUM(status = 'Present'), 0) + 0.5 * COALESCE(SUM(status = 'Half Day'), 0),
           COALESCE(SUM(status = 'Holiday'), 0),
           COALESCE(SUM(status = 'On Leave'), 0)
      INTO v_attended, v_holidays, v_leave
      FROM Attendance
     WHERE employee_id = p_employee_id
       AND attendance_date BETWEEN v_start AND v_end
       AND WEEKDAY(attendance_date) < 5;

    SET v_expected = Get_Weekdays_In_Month(p_month, p_year) - v_holidays - v_leave;
    IF v_expected <= 0 THEN
        RETURN NULL;                       -- whole month on leave/holiday: undefined
    END IF;
    RETURN ROUND(LEAST(v_attended / v_expected * 100, 100), 2);
END$$

-- Net salary of an already generated payroll row (NULL if not generated)
CREATE FUNCTION Get_Net_Salary(
    p_employee_id INT UNSIGNED, p_month TINYINT, p_year SMALLINT)
RETURNS DECIMAL(12,2)
READS SQL DATA
BEGIN
    DECLARE v_net DECIMAL(12,2) DEFAULT NULL;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_net = NULL;

    IF p_month IS NULL OR p_year IS NULL
       OR p_month NOT BETWEEN 1 AND 12 OR p_year NOT BETWEEN 2000 AND 2100 THEN
        SIGNAL SQLSTATE '22003' SET MESSAGE_TEXT = 'Invalid month or year';
    END IF;

    SELECT net_salary INTO v_net
      FROM Payroll
     WHERE employee_id = p_employee_id AND pay_month = p_month AND pay_year = p_year;
    RETURN v_net;
END$$

DELIMITER ;
