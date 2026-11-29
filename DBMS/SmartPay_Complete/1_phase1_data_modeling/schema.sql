-- =====================================================================
-- SmartPay - Payroll & Attendance Management System
-- Phase 1: FINAL schema (frozen for Phases 2-5)  | MySQL 8.0.16+
-- =====================================================================
CREATE DATABASE IF NOT EXISTS smartpay
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE smartpay;

-- 1. DEPARTMENT (head FK added after Employee exists: circular reference)
CREATE TABLE Department (
  department_id    INT UNSIGNED NOT NULL AUTO_INCREMENT,
  department_name  VARCHAR(80)  NOT NULL,
  location         VARCHAR(80)  NULL,
  head_employee_id INT UNSIGNED NULL,
  created_at       TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT pk_department      PRIMARY KEY (department_id),
  CONSTRAINT uq_department_name UNIQUE (department_name),
  CONSTRAINT uq_department_head UNIQUE (head_employee_id),
  CONSTRAINT chk_department_name CHECK (CHAR_LENGTH(TRIM(department_name)) > 0)
) ENGINE=InnoDB;

-- 2. EMPLOYEE
CREATE TABLE Employee (
  employee_id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
  employee_code       VARCHAR(10)  NOT NULL,
  first_name          VARCHAR(50)  NOT NULL,
  last_name           VARCHAR(50)  NOT NULL,
  email               VARCHAR(100) NOT NULL,
  phone               VARCHAR(15)  NOT NULL,
  gender              ENUM('Male','Female','Other') NOT NULL,
  date_of_birth       DATE         NOT NULL,
  address             VARCHAR(255) NULL,
  department_id       INT UNSIGNED NOT NULL,
  designation         VARCHAR(80)  NOT NULL,
  manager_id          INT UNSIGNED NULL,
  date_of_joining     DATE         NOT NULL,
  date_of_exit        DATE         NULL,
  employment_status   ENUM('Active','Resigned','Terminated') NOT NULL DEFAULT 'Active',
  pan_number          CHAR(10)     NULL,
  bank_name           VARCHAR(80)  NOT NULL,
  bank_account_number VARCHAR(20)  NOT NULL,
  created_at          TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at          TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT pk_employee       PRIMARY KEY (employee_id),
  CONSTRAINT uq_employee_code  UNIQUE (employee_code),
  CONSTRAINT uq_employee_email UNIQUE (email),
  CONSTRAINT uq_employee_phone UNIQUE (phone),
  CONSTRAINT uq_employee_pan   UNIQUE (pan_number),
  CONSTRAINT fk_emp_department FOREIGN KEY (department_id)
      REFERENCES Department (department_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_emp_manager    FOREIGN KEY (manager_id)
      REFERENCES Employee (employee_id) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT chk_emp_code   CHECK (REGEXP_LIKE(employee_code, '^EMP[0-9]{3,6}$', 'c')),
  CONSTRAINT chk_emp_email  CHECK (email LIKE '%_@_%._%'),
  CONSTRAINT chk_emp_phone  CHECK (REGEXP_LIKE(phone, '^[0-9]{10,15}$')),
  CONSTRAINT chk_emp_pan    CHECK (pan_number IS NULL OR REGEXP_LIKE(pan_number, '^[A-Z]{5}[0-9]{4}[A-Z]$', 'c')),
  CONSTRAINT chk_emp_dob    CHECK (date_of_birth < date_of_joining),
  CONSTRAINT chk_emp_exit   CHECK (date_of_exit IS NULL OR date_of_exit >= date_of_joining),
  CONSTRAINT chk_emp_status CHECK (
      (employment_status = 'Active' AND date_of_exit IS NULL) OR
      (employment_status <> 'Active' AND date_of_exit IS NOT NULL))
) ENGINE=InnoDB;

ALTER TABLE Department
  ADD CONSTRAINT fk_dept_head FOREIGN KEY (head_employee_id)
      REFERENCES Employee (employee_id) ON DELETE SET NULL ON UPDATE CASCADE;

-- 3. USER_LOGIN (1:1 with Employee)
CREATE TABLE User_Login (
  user_id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
  employee_id     INT UNSIGNED NOT NULL,
  username        VARCHAR(50)  NOT NULL,
  password_hash   VARCHAR(255) NOT NULL,
  role            ENUM('HR_ADMIN','EMPLOYEE') NOT NULL DEFAULT 'EMPLOYEE',
  is_active       TINYINT(1)   NOT NULL DEFAULT 1,
  failed_attempts TINYINT UNSIGNED NOT NULL DEFAULT 0,
  last_login      DATETIME     NULL,
  created_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT pk_user_login     PRIMARY KEY (user_id),
  CONSTRAINT uq_login_username UNIQUE (username),
  CONSTRAINT uq_login_employee UNIQUE (employee_id),
  CONSTRAINT fk_login_employee FOREIGN KEY (employee_id)
      REFERENCES Employee (employee_id) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT chk_login_username CHECK (CHAR_LENGTH(username) >= 4),
  CONSTRAINT chk_login_hash     CHECK (CHAR_LENGTH(password_hash) >= 60),
  CONSTRAINT chk_login_active   CHECK (is_active IN (0,1))
) ENGINE=InnoDB;

-- 4. SALARY (history via effective dates; one open-ended row per employee)
CREATE TABLE Salary (
  salary_id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
  employee_id       INT UNSIGNED NOT NULL,
  basic_salary      DECIMAL(12,2) NOT NULL,
  hra               DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  special_allowance DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  other_allowance   DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  pf_percent        DECIMAL(5,2)  NOT NULL DEFAULT 12.00,
  effective_from    DATE          NOT NULL,
  effective_to      DATE          NULL,
  revision_reason   VARCHAR(100)  NOT NULL DEFAULT 'Initial Salary',
  created_by        INT UNSIGNED  NULL,
  created_at        TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  is_current        TINYINT GENERATED ALWAYS AS (IF(effective_to IS NULL, 1, NULL)) STORED,
  CONSTRAINT pk_salary PRIMARY KEY (salary_id),
  CONSTRAINT uq_salary_emp_from    UNIQUE (employee_id, effective_from),
  CONSTRAINT uq_salary_one_current UNIQUE (employee_id, is_current),
  CONSTRAINT fk_salary_employee FOREIGN KEY (employee_id)
      REFERENCES Employee (employee_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_salary_created_by FOREIGN KEY (created_by)
      REFERENCES User_Login (user_id) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT chk_salary_basic   CHECK (basic_salary > 0),
  CONSTRAINT chk_salary_hra     CHECK (hra >= 0),
  CONSTRAINT chk_salary_special CHECK (special_allowance >= 0),
  CONSTRAINT chk_salary_other   CHECK (other_allowance >= 0),
  CONSTRAINT chk_salary_pf      CHECK (pf_percent BETWEEN 0 AND 100),
  CONSTRAINT chk_salary_dates   CHECK (effective_to IS NULL OR effective_to >= effective_from)
) ENGINE=InnoDB;

-- 5. LEAVE_REQUEST (the "Leave" entity; LEAVE is a reserved word in MySQL)
CREATE TABLE Leave_Request (
  leave_id       INT UNSIGNED NOT NULL AUTO_INCREMENT,
  employee_id    INT UNSIGNED NOT NULL,
  leave_type     ENUM('Casual','Sick','Earned','Maternity','Paternity','Unpaid') NOT NULL,
  start_date     DATE         NOT NULL,
  end_date       DATE         NOT NULL,
  total_days     SMALLINT GENERATED ALWAYS AS (DATEDIFF(end_date, start_date) + 1) STORED,
  reason         VARCHAR(255) NOT NULL,
  status         ENUM('Pending','Approved','Rejected','Cancelled') NOT NULL DEFAULT 'Pending',
  applied_on     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  reviewed_by    INT UNSIGNED NULL,
  reviewed_on    DATETIME     NULL,
  review_remarks VARCHAR(255) NULL,
  CONSTRAINT pk_leave PRIMARY KEY (leave_id),
  CONSTRAINT fk_leave_employee FOREIGN KEY (employee_id)
      REFERENCES Employee (employee_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_leave_reviewer FOREIGN KEY (reviewed_by)
      REFERENCES User_Login (user_id) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT chk_leave_dates    CHECK (end_date >= start_date),
  CONSTRAINT chk_leave_reviewed CHECK (status NOT IN ('Approved','Rejected') OR reviewed_on IS NOT NULL),
  CONSTRAINT chk_leave_pending  CHECK (status <> 'Pending' OR reviewed_on IS NULL)
) ENGINE=InnoDB;

-- 6. ATTENDANCE (one row per employee per date)
CREATE TABLE Attendance (
  attendance_id   BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  employee_id     INT UNSIGNED NOT NULL,
  attendance_date DATE         NOT NULL,
  check_in_time   TIME         NULL,
  check_out_time  TIME         NULL,
  status          ENUM('Present','Half Day','Absent','On Leave','Holiday') NOT NULL,
  leave_id        INT UNSIGNED NULL,
  remarks         VARCHAR(150) NULL,
  recorded_by     INT UNSIGNED NULL,
  created_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  is_late    TINYINT(1) GENERATED ALWAYS AS
             (IF(check_in_time IS NOT NULL AND check_in_time > '09:30:00', 1, 0)) STORED,
  work_hours DECIMAL(5,2) GENERATED ALWAYS AS
             (IF(check_in_time IS NULL OR check_out_time IS NULL, NULL,
                 ROUND(TIME_TO_SEC(TIMEDIFF(check_out_time, check_in_time)) / 3600, 2))) STORED,
  CONSTRAINT pk_attendance PRIMARY KEY (attendance_id),
  CONSTRAINT uq_att_emp_date UNIQUE (employee_id, attendance_date),
  CONSTRAINT fk_att_employee FOREIGN KEY (employee_id)
      REFERENCES Employee (employee_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_att_leave FOREIGN KEY (leave_id)
      REFERENCES Leave_Request (leave_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_att_recorded_by FOREIGN KEY (recorded_by)
      REFERENCES User_Login (user_id) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT chk_att_times    CHECK (check_in_time IS NULL OR check_out_time IS NULL OR check_out_time > check_in_time),
  CONSTRAINT chk_att_out_in   CHECK (check_out_time IS NULL OR check_in_time IS NOT NULL),
  CONSTRAINT chk_att_present  CHECK (status NOT IN ('Present','Half Day') OR check_in_time IS NOT NULL),
  CONSTRAINT chk_att_nonwork  CHECK (status IN ('Present','Half Day') OR (check_in_time IS NULL AND check_out_time IS NULL))
) ENGINE=InnoDB;

-- 7. PAYROLL (one row per employee per month/year)
CREATE TABLE Payroll (
  payroll_id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
  employee_id        INT UNSIGNED NOT NULL,
  salary_id          INT UNSIGNED NOT NULL,
  pay_month          TINYINT UNSIGNED  NOT NULL,
  pay_year           SMALLINT UNSIGNED NOT NULL,
  total_working_days TINYINT UNSIGNED  NOT NULL,
  days_present       DECIMAL(4,1) NOT NULL DEFAULT 0.0,
  paid_leave_days    DECIMAL(4,1) NOT NULL DEFAULT 0.0,
  lop_days           DECIMAL(4,1) NOT NULL DEFAULT 0.0,
  gross_salary       DECIMAL(12,2) NOT NULL,
  tax_deduction      DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  pf_deduction       DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  other_deduction    DECIMAL(12,2) NOT NULL DEFAULT 0.00,
  net_salary         DECIMAL(12,2) GENERATED ALWAYS AS
                     (gross_salary - tax_deduction - pf_deduction - other_deduction) STORED,
  payment_status     ENUM('Generated','Paid') NOT NULL DEFAULT 'Generated',
  payment_date       DATE NULL,
  payment_mode       ENUM('Bank Transfer','Cheque','Cash') NOT NULL DEFAULT 'Bank Transfer',
  generated_by       INT UNSIGNED NOT NULL,
  generated_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT pk_payroll PRIMARY KEY (payroll_id),
  CONSTRAINT uq_payroll_emp_period UNIQUE (employee_id, pay_year, pay_month),
  CONSTRAINT fk_pay_employee FOREIGN KEY (employee_id)
      REFERENCES Employee (employee_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_pay_salary FOREIGN KEY (salary_id)
      REFERENCES Salary (salary_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_pay_generated_by FOREIGN KEY (generated_by)
      REFERENCES User_Login (user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT chk_pay_month  CHECK (pay_month BETWEEN 1 AND 12),
  CONSTRAINT chk_pay_year   CHECK (pay_year BETWEEN 2000 AND 2100),
  CONSTRAINT chk_pay_wdays  CHECK (total_working_days BETWEEN 1 AND 31),
  CONSTRAINT chk_pay_days   CHECK (days_present >= 0 AND paid_leave_days >= 0 AND lop_days >= 0
                              AND days_present <= total_working_days
                              AND paid_leave_days <= total_working_days
                              AND lop_days <= total_working_days),
  CONSTRAINT chk_pay_gross  CHECK (gross_salary >= 0),
  CONSTRAINT chk_pay_deduct CHECK (tax_deduction >= 0 AND pf_deduction >= 0 AND other_deduction >= 0
                              AND gross_salary >= tax_deduction + pf_deduction + other_deduction),
  CONSTRAINT chk_pay_paid   CHECK (
      (payment_status = 'Paid'      AND payment_date IS NOT NULL) OR
      (payment_status = 'Generated' AND payment_date IS NULL))
) ENGINE=InnoDB;
