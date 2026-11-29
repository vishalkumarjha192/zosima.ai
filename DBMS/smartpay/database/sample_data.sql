-- =====================================================================
-- SmartPay Phase 2: sample_data.sql
-- Load order: schema.sql -> functions.sql -> procedures.sql -> triggers.sql -> sample_data.sql
-- Demo logins: HR users (neha.sharma, rahul.verma) password Admin@123;
--              all other employees password Employee@123.
-- Needs the server clock to be after 31-Oct-2026 (payroll is generated only for finished months).
-- =====================================================================
USE smartpay;

-- 1. Departments (head assigned after employees exist)
INSERT INTO Department (department_name, location) VALUES
 ('Engineering',      'Pune - Hinjewadi'),
 ('Human Resources',  'Pune - Hinjewadi'),
 ('Quality Assurance','Pune - Kharadi');

-- 2. Employees (12 across 3 departments); manager rows always refer to earlier employee_id
INSERT INTO Employee (employee_code, first_name, last_name, email, phone, gender, date_of_birth, address,
                      department_id, designation, manager_id, date_of_joining, pan_number, bank_name, bank_account_number)
VALUES
 ('EMP001','Neha',   'Sharma','neha.sharma@smartpay.example',  '9810000001','Female','1988-03-14','Baner, Pune',        2,'HR Manager',                 NULL,'2019-04-01','BQRPS4412A','HDFC Bank', '50100234567801'),
 ('EMP002','Rahul',  'Verma', 'rahul.verma@smartpay.example',  '9810000002','Male',  '1994-09-02','Wakad, Pune',        2,'HR Executive',               1,   '2022-07-11','CXTPV7781B','ICICI Bank','004501234567'),
 ('EMP003','Amit',   'Patel', 'amit.patel@smartpay.example',   '9810000003','Male',  '1985-11-23','Aundh, Pune',        1,'Engineering Manager',        NULL,'2018-06-04','DMYPP2093C','HDFC Bank', '50100234567803'),
 ('EMP004','Priya',  'Nair',  'priya.nair@smartpay.example',   '9810000004','Female','1991-06-30','Kothrud, Pune',      1,'Senior Software Engineer',   3,   '2020-02-03','EJNPN5530D','SBI',       '31245678901'),
 ('EMP005','Rohan',  'Mehta', 'rohan.mehta@smartpay.example',  '9810000005','Male',  '1996-01-18','Hinjewadi, Pune',    1,'Software Engineer',          3,   '2022-09-05','FKHPM1846E','Axis Bank', '917010012345'),
 ('EMP006','Sneha',  'Iyer',  'sneha.iyer@smartpay.example',   '9810000006','Female','1997-08-09','Viman Nagar, Pune',  1,'Software Engineer',          3,   '2023-01-16','GLWPI9027F','ICICI Bank','004501234568'),
 ('EMP007','Karan',  'Singh', 'karan.singh@smartpay.example',  '9810000007','Male',  '2001-12-05','Pimple Saudagar, Pune',1,'Junior Software Engineer', 3,   '2025-07-14','HNSPS3369G','SBI',       '31245678902'),
 ('EMP008','Divya',  'Reddy', 'divya.reddy@smartpay.example',  '9810000008','Female','1993-04-27','Balewadi, Pune',     1,'DevOps Engineer',            3,   '2021-08-23','JPRPR6158H','HDFC Bank', '50100234567808'),
 ('EMP009','Arjun',  'Kapoor','arjun.kapoor@smartpay.example', '9810000009','Male',  '1989-10-12','Kharadi, Pune',      3,'QA Lead',                    3,   '2019-11-18','KQDPK0472J','Axis Bank', '917010012346'),
 ('EMP010','Meera',  'Joshi', 'meera.joshi@smartpay.example',  '9810000010','Female','1995-02-21','Magarpatta, Pune',   3,'QA Engineer',                9,   '2022-03-07','LRMPJ8814K','ICICI Bank','004501234569'),
 ('EMP011','Vikram', 'Rao',   'vikram.rao@smartpay.example',   '9810000011','Male',  '1998-07-16','Hadapsar, Pune',     3,'QA Engineer',                9,   '2024-05-20','MSVPR2235L','SBI',       '31245678903'),
 ('EMP012','Ananya', 'Das',   'ananya.das@smartpay.example',   '9810000012','Female','2002-05-03','Yerwada, Pune',      3,'Junior QA Engineer',         9,   '2025-08-04','NTAPD7640M','HDFC Bank', '50100234567812');

UPDATE Department SET head_employee_id = 3 WHERE department_id = 1;
UPDATE Department SET head_employee_id = 1 WHERE department_id = 2;
UPDATE Department SET head_employee_id = 9 WHERE department_id = 3;

-- 3. Logins (user_id = employee_id here). Hashes: Werkzeug PBKDF2-SHA256.
SET @hr_hash  = 'pbkdf2:sha256:1000000$na79vSUySi6GEkrF$efa133777eb47bdbf9600956d57283d7499a0f0ba5d67102b7878df3e32a2dd3';
SET @emp_hash = 'pbkdf2:sha256:1000000$HhoT833aV0EJlDQ3$3cb3d4918fa9185e534acc36cd336a899a6e9c643e7f82ecd77a8713934814aa';
INSERT INTO User_Login (employee_id, username, password_hash, role)
SELECT employee_id, LOWER(CONCAT(first_name, '.', last_name)),
       IF(employee_id IN (1, 2), @hr_hash, @emp_hash),
       IF(employee_id IN (1, 2), 'HR_ADMIN', 'EMPLOYEE')
  FROM Employee ORDER BY employee_id;

-- 4. Salary structures (different packages; 4 employees have revision history)
INSERT INTO Salary (employee_id, basic_salary, hra, special_allowance, other_allowance, pf_percent,
                    effective_from, effective_to, revision_reason, created_by) VALUES
 (1, 70000, 28000, 22000, 5000, 12.00, '2019-04-01', NULL,         'Joining salary', 1),
 (2, 32000, 12800,  8000, 2000, 12.00, '2022-07-11', NULL,         'Joining salary', 1),
 (3, 80000, 32000, 28000, 4000, 12.00, '2018-06-04', '2024-03-31', 'Joining salary', 1),
 (3,100000, 40000, 35000, 5000, 12.00, '2024-04-01', '2026-03-31', 'Annual appraisal 2024', 1),
 (3,110000, 44000, 40000, 6000, 12.00, '2026-04-01', NULL,         'Annual appraisal 2026', 1),
 (4, 70000, 28000, 20000, 4000, 12.00, '2025-01-01', '2026-03-31', 'Promotion to Senior Engineer', 1),
 (4, 80000, 32000, 25000, 4000, 12.00, '2026-04-01', NULL,         'Annual appraisal 2026', 1),
 (5, 48000, 19200, 12000, 2500, 12.00, '2025-06-01', '2026-03-31', 'Annual appraisal 2025', 1),
 (5, 55000, 22000, 14000, 3000, 12.00, '2026-04-01', NULL,         'Annual appraisal 2026', 1),
 (6, 52000, 20800, 13000, 3000, 12.00, '2023-01-16', NULL,         'Joining salary', 1),
 (7, 30000, 12000,  6000, 2000, 12.00, '2025-07-14', NULL,         'Joining salary', 1),
 (8, 58000, 23200, 15000, 3000, 12.00, '2025-03-01', '2026-08-31', 'Annual appraisal 2025', 1),
 (8, 62000, 24800, 16000, 3000, 12.00, '2026-09-01', NULL,         'Mid-year revision', 1),
 (9, 75000, 30000, 20000, 4000, 12.00, '2019-11-18', NULL,         'Joining salary', 1),
 (10,40000, 16000,  9000, 2000, 12.00, '2022-03-07', NULL,         'Joining salary', 1),
 (11,38000, 15200,  8000, 2000, 10.00, '2024-05-20', NULL,         'Joining salary', 1),
 (12,26000, 10400,  5000, 1500, 12.00, '2025-08-04', NULL,         'Joining salary', 1);

-- 5. Leave applications: Approved, Rejected, Pending and Cancelled
INSERT INTO Leave_Request (employee_id, leave_type, start_date, end_date, reason, status,
                           applied_on, reviewed_by, reviewed_on, review_remarks) VALUES
 (4, 'Casual','2026-08-10','2026-08-11','Family function',          'Approved','2026-08-03 10:15:00',1,'2026-08-04 09:30:00','Approved'),
 (5, 'Sick',  '2026-08-24','2026-08-26','Viral fever',              'Approved','2026-08-24 08:40:00',2,'2026-08-24 11:00:00','Get well soon'),
 (6, 'Earned','2026-09-21','2026-09-25','Vacation',                 'Approved','2026-09-01 12:00:00',1,'2026-09-02 10:00:00','Approved'),
 (7, 'Unpaid','2026-09-07','2026-09-11','Personal work out of town','Approved','2026-08-28 15:20:00',2,'2026-08-29 10:10:00','Approved as unpaid leave'),
 (3, 'Earned','2026-10-05','2026-10-09','Annual vacation',          'Approved','2026-09-15 09:00:00',1,'2026-09-16 09:45:00','Approved'),
 (9, 'Casual','2026-10-12','2026-10-13','Home repairs',             'Approved','2026-10-06 14:00:00',1,'2026-10-07 10:00:00','Approved'),
 (10,'Sick',  '2026-10-26','2026-10-27','Dental procedure',         'Approved','2026-10-23 16:30:00',2,'2026-10-24 09:00:00','Approved'),
 (12,'Casual','2026-10-29','2026-10-30','Cousin wedding',           'Approved','2026-10-19 11:00:00',1,'2026-10-20 10:30:00','Approved'),
 (8, 'Casual','2026-08-17','2026-08-17','Personal',                 'Rejected','2026-08-14 17:00:00',1,'2026-08-14 18:10:00','Critical release scheduled'),
 (11,'Casual','2026-09-28','2026-09-29','Trip',                     'Rejected','2026-09-24 10:00:00',2,'2026-09-24 12:00:00','Team short-staffed, please reapply'),
 (9, 'Casual','2026-09-01','2026-09-02','Travel plan changed',      'Cancelled','2026-08-25 09:00:00',NULL,NULL,NULL),
 (12,'Sick',  '2026-11-23','2026-11-24','Medical appointment',      'Pending', '2026-11-18 09:20:00',NULL,NULL,NULL),
 (2, 'Casual','2026-11-26','2026-11-26','Personal errand',          'Pending', '2026-11-19 10:05:00',NULL,NULL,NULL),
 (4, 'Earned','2026-12-21','2026-12-31','Year-end vacation',        'Pending', '2026-11-17 18:00:00',NULL,NULL,NULL);

-- 6. Attendance for Aug-Oct 2026 (weekdays only, deterministic pseudo-random pattern)
--    Company holidays: 14-Sep, 02-Oct, 20-Oct. Approved leave days become 'On Leave'.
--    Employees 7 and 11 have more absences; employee 10 has more late marks (for Phase 3 reports).
INSERT INTO Attendance (employee_id, attendance_date, check_in_time, check_out_time, status, leave_id, remarks, recorded_by)
WITH RECURSIVE days AS (
    SELECT DATE '2026-08-01' AS dt
    UNION ALL
    SELECT DATE_ADD(dt, INTERVAL 1 DAY) FROM days WHERE dt < '2026-10-31'
),
base AS (
    SELECT e.employee_id, d.dt, l.leave_id,
           MOD(e.employee_id * 31 + TO_DAYS(d.dt) * 17, 100) AS h
      FROM Employee e
      JOIN days d ON WEEKDAY(d.dt) < 5 AND d.dt >= e.date_of_joining
      LEFT JOIN Leave_Request l ON l.employee_id = e.employee_id AND l.status = 'Approved'
                               AND d.dt BETWEEN l.start_date AND l.end_date
),
typed AS (
    SELECT b.*,
           CASE WHEN b.dt IN ('2026-09-14','2026-10-02','2026-10-20') THEN 'Holiday'
                WHEN b.leave_id IS NOT NULL THEN 'On Leave'
                WHEN b.h < 3 + IF(b.employee_id IN (7, 11), 12, 0) THEN 'Absent'
                WHEN b.h < 7 + IF(b.employee_id IN (7, 11), 12, 0) THEN 'Half Day'
                ELSE 'Present' END AS st,
           IF(MOD(b.h, 13) = 0 OR (b.employee_id = 10 AND MOD(b.h, 5) = 0),
              ADDTIME('09:35:00', SEC_TO_TIME(60 * MOD(b.h, 20))),
              ADDTIME('08:50:00', SEC_TO_TIME(60 * MOD(b.h * 3 + b.employee_id, 40)))) AS tin
      FROM base b
)
SELECT t.employee_id, t.dt,
       IF(t.st IN ('Present','Half Day'), t.tin, NULL),
       CASE t.st WHEN 'Present'  THEN ADDTIME(t.tin, SEC_TO_TIME(60 * (510 + MOD(t.h * 7, 45))))
                 WHEN 'Half Day' THEN ADDTIME(t.tin, '04:00:00') END,
       t.st,
       IF(t.st = 'On Leave', t.leave_id, NULL),
       CASE t.st WHEN 'Holiday' THEN 'Company holiday' WHEN 'On Leave' THEN 'Approved leave' END,
       1
  FROM typed t;

-- 7. Payroll for Aug, Sep, Oct 2026 via the stored procedure (HR user_id 1 generates it)
CALL Generate_Payroll(8, 2026, 1, @created_aug, @skipped_aug);
CALL Generate_Payroll(9, 2026, 1, @created_sep, @skipped_sep);
CALL Generate_Payroll(10, 2026, 1, @created_oct, @skipped_oct);
SELECT @created_aug AS aug_created, @created_sep AS sep_created, @created_oct AS oct_created;

-- August and September salaries were paid; October is generated but not yet paid
UPDATE Payroll SET payment_status = 'Paid', payment_date = '2026-09-01' WHERE pay_year = 2026 AND pay_month = 8;
UPDATE Payroll SET payment_status = 'Paid', payment_date = '2026-10-01' WHERE pay_year = 2026 AND pay_month = 9;
