# Phase 1: Data modeling (ER diagram, normalization, functional dependencies, relational schema)

These sections are taken unchanged from the final report. The executable schema is `schema.sql`; the ER diagram source is `ER_diagram.mmd` (render it at https://mermaid.live).

## 10. ER Diagram

### 10.1 Diagram (Mermaid)

The diagram below is written in Mermaid syntax and can be rendered at mermaid.live or in any Mermaid-enabled viewer. [Insert the rendered image of this diagram here if your submission needs a picture.] The audit columns created_at and updated_at are left out for clarity.

```mermaid
erDiagram
    DEPARTMENT ||--o{ EMPLOYEE : employs
    EMPLOYEE |o--o| DEPARTMENT : heads
    EMPLOYEE |o--o{ EMPLOYEE : manages
    EMPLOYEE ||--o| USER_LOGIN : has_login
    EMPLOYEE ||--o{ ATTENDANCE : has
    EMPLOYEE ||--o{ LEAVE_REQUEST : applies
    EMPLOYEE ||--o{ SALARY : salary_history
    EMPLOYEE ||--o{ PAYROLL : is_paid
    SALARY ||--o{ PAYROLL : applied_in
    LEAVE_REQUEST |o--o{ ATTENDANCE : marks_on_leave
    USER_LOGIN |o--o{ LEAVE_REQUEST : reviews
    USER_LOGIN |o--o{ ATTENDANCE : records
    USER_LOGIN |o--o{ SALARY : creates
    USER_LOGIN ||--o{ PAYROLL : generates

    DEPARTMENT {
        int department_id PK
        string department_name UK
        string location
        int head_employee_id FK
    }
    EMPLOYEE {
        int employee_id PK
        string employee_code UK
        string first_name
        string last_name
        string email UK
        string phone UK
        string gender
        date date_of_birth
        string address
        int department_id FK
        string designation
        int manager_id FK
        date date_of_joining
        date date_of_exit
        string employment_status
        string pan_number UK
        string bank_name
        string bank_account_number
    }
    USER_LOGIN {
        int user_id PK
        int employee_id FK
        string username UK
        string password_hash
        string role
        boolean is_active
        int failed_attempts
        datetime last_login
    }
    SALARY {
        int salary_id PK
        int employee_id FK
        decimal basic_salary
        decimal hra
        decimal special_allowance
        decimal other_allowance
        decimal pf_percent
        date effective_from
        date effective_to
        string revision_reason
        int created_by FK
    }
    LEAVE_REQUEST {
        int leave_id PK
        int employee_id FK
        string leave_type
        date start_date
        date end_date
        int total_days
        string reason
        string status
        datetime applied_on
        int reviewed_by FK
        datetime reviewed_on
        string review_remarks
    }
    ATTENDANCE {
        bigint attendance_id PK
        int employee_id FK
        date attendance_date
        time check_in_time
        time check_out_time
        string status
        int leave_id FK
        string remarks
        int recorded_by FK
        boolean is_late
        decimal work_hours
    }
    PAYROLL {
        int payroll_id PK
        int employee_id FK
        int salary_id FK
        int pay_month
        int pay_year
        int total_working_days
        decimal days_present
        decimal paid_leave_days
        decimal lop_days
        decimal gross_salary
        decimal tax_deduction
        decimal pf_deduction
        decimal other_deduction
        decimal net_salary
        string payment_status
        date payment_date
        string payment_mode
        int generated_by FK
    }
```

### 10.2 Entities and keys

| Entity | Purpose | Primary key | Foreign keys | Unique keys |
|---|---|---|---|---|
| Department | Organisational units | department_id | head_employee_id → Employee | department_name, head_employee_id |
| Employee | Person master record | employee_id | department_id, manager_id | employee_code, email, phone, pan_number |
| User_Login | Credentials and role | user_id | employee_id | username, employee_id |
| Salary | Salary structure with history | salary_id | employee_id, created_by | (employee_id, effective_from), (employee_id, is_current) |
| Leave_Request | Leave applications and approval | leave_id | employee_id, reviewed_by | – |
| Attendance | Daily attendance | attendance_id | employee_id, leave_id, recorded_by | (employee_id, attendance_date) |
| Payroll | Monthly payslip record | payroll_id | employee_id, salary_id, generated_by | (employee_id, pay_year, pay_month) |

The entity named Leave in the requirements is implemented as the table **Leave_Request**, because LEAVE is a reserved word in MySQL.

### 10.3 Relationships and cardinalities

| Relationship | Cardinality | Meaning |
|---|---|---|
| Department → Employee | 1 : M | Every employee belongs to exactly one department |
| Employee ↔ Department (head) | 1 : 1, optional | A department has at most one head; an employee heads at most one department |
| Employee → Employee (manager) | 1 : M, recursive | An employee reports to at most one manager |
| Employee ↔ User_Login | 1 : 1 | Every sign-in account belongs to one employee (HR staff are employees too) |
| Employee → Attendance | 1 : M | At most one record per employee per date |
| Employee → Leave_Request | 1 : M | Many leave requests over time |
| Employee → Salary | 1 : M | Salary history; only one row may be open-ended |
| Employee → Payroll | 1 : M | At most one payroll row per employee per month and year |
| Salary → Payroll | 1 : M | The salary structure used for a payslip |
| Leave_Request → Attendance | 1 : M, optional | An approved leave marks many On Leave days |

There is no true many-to-many relationship. The pairs that look many-to-many over time (Employee and Salary, Employee and Payroll) are resolved as one-to-many with a date or period in the key.

---

## 11. Database Normalization

### 11.1 Purpose

Normalization organises attributes into tables so that every non-key attribute depends on the key, the whole key, and nothing but the key. It removes redundancy and prevents insertion, update and deletion anomalies.

### 11.2 Unnormalized starting point

Imagine one wide payroll sheet in which each row holds: employee code, name, e-mail, department name and head, designation, bank details, a list of attendance days, a list of leave periods, salary components, tax, provident fund and net salary. Such a sheet has serious anomalies: renaming a department means editing many rows; a new department cannot exist before it has an employee; many attendance days sit in one cell; and a salary revision overwrites the old value.

### 11.3 First normal form (1NF)

**Rule:** every cell holds one atomic value, there are no repeating groups, and every row is identified by a key.

**Applied:** the repeating groups (attendance days, leave periods, salary revisions and monthly payslips) were moved into their own tables, **Attendance, Leave_Request, Salary and Payroll**, each with its own primary key. A list of attendance days became one row per employee per day. Status values such as Present or Approved are single atomic values.

### 11.4 Second normal form (2NF)

**Rule:** the table is in 1NF and no non-key attribute depends on only part of a composite key.

**Applied:** consider a table keyed by (employee_id, attendance_date) that also stores employee_name and department_name. The name depends only on employee_id, which is a partial dependency, so it belongs in Employee. In SmartPay every table has a single-column surrogate primary key, and the natural composite keys, for example (employee_id, attendance_date) and (employee_id, pay_year, pay_month), are declared UNIQUE, with every other attribute depending on the whole of that key.

### 11.5 Third normal form (3NF)

**Rule:** the table is in 2NF and no non-key attribute depends on another non-key attribute (no transitive dependency).

**Applied:**

- employee_id → department_id → department_name, location. Department details were moved into the **Department** table.
- payroll_id → salary_id → basic_salary, hra, allowances. A payslip stores only salary_id; the components live once in **Salary**.
- employee_id → manager_id. The manager's details are not copied; the manager is another Employee row (a self-reference).
- Credentials were separated into **User_Login**, because they have a different life cycle and a different security level from personal data.

### 11.6 Boyce-Codd normal form (BCNF)

In all seven tables every determinant (the left side of a functional dependency in Section 11.7) is a candidate key, so the schema also satisfies BCNF.

### 11.7 Functional dependencies

| Table | Functional dependencies |
|---|---|
| Department | department_id → department_name, location, head_employee_id; department_name → department_id; head_employee_id → department_id |
| Employee | employee_id → all other attributes; employee_code → employee_id; email → employee_id; phone → employee_id; pan_number → employee_id |
| User_Login | user_id → all other attributes; username → user_id; employee_id → user_id |
| Salary | salary_id → all other attributes; (employee_id, effective_from) → all other attributes |
| Leave_Request | leave_id → all other attributes; (start_date, end_date) → total_days (generated) |
| Attendance | attendance_id → all other attributes; (employee_id, attendance_date) → all other attributes; check_in_time → is_late and (check_in_time, check_out_time) → work_hours (both generated) |
| Payroll | payroll_id → all other attributes; (employee_id, pay_year, pay_month) → all other attributes; (gross_salary, tax_deduction, pf_deduction, other_deduction) → net_salary (generated) |

### 11.8 Controlled redundancy

- **Generated columns.** Five values that could be calculated are generated by MySQL and cannot be typed by hand, so they can never become inconsistent: `Salary.is_current`, `Leave_Request.total_days`, `Attendance.is_late`, `Attendance.work_hours` and `Payroll.net_salary`.
- **One deliberate redundancy.** `Payroll` stores `gross_salary`, `tax_deduction`, `pf_deduction` and `other_deduction` as a snapshot. They could be recomputed from Salary and attendance, but a payslip that has been issued must not change when a salary row is corrected later. The values are produced only by the `Generate_Payroll` procedure and are protected by a trigger and CHECK constraints.

---

## 12. Relational Schema

### 12.1 Schema in relational notation

PK = primary key, FK = foreign key, UK = unique key, * = generated column.

```
Department(department_id PK, department_name UK, location, head_employee_id FK→Employee UK)
Employee(employee_id PK, employee_code UK, first_name, last_name, email UK, phone UK, gender,
         date_of_birth, address, department_id FK→Department, designation, manager_id FK→Employee,
         date_of_joining, date_of_exit, employment_status, pan_number UK, bank_name, bank_account_number)
User_Login(user_id PK, employee_id FK→Employee UK, username UK, password_hash, role, is_active,
           failed_attempts, last_login)
Salary(salary_id PK, employee_id FK→Employee, basic_salary, hra, special_allowance, other_allowance,
       pf_percent, effective_from, effective_to, revision_reason, created_by FK→User_Login, is_current*)
       UNIQUE(employee_id, effective_from), UNIQUE(employee_id, is_current)
Leave_Request(leave_id PK, employee_id FK→Employee, leave_type, start_date, end_date, total_days*,
              reason, status, applied_on, reviewed_by FK→User_Login, reviewed_on, review_remarks)
Attendance(attendance_id PK, employee_id FK→Employee, attendance_date, check_in_time, check_out_time,
           status, leave_id FK→Leave_Request, remarks, recorded_by FK→User_Login, is_late*, work_hours*)
           UNIQUE(employee_id, attendance_date)
Payroll(payroll_id PK, employee_id FK→Employee, salary_id FK→Salary, pay_month, pay_year,
        total_working_days, days_present, paid_leave_days, lop_days, gross_salary, tax_deduction,
        pf_deduction, other_deduction, net_salary*, payment_status, payment_date, payment_mode,
        generated_by FK→User_Login, generated_at)
        UNIQUE(employee_id, pay_year, pay_month)
```

### 12.2 Referential integrity and delete/update rules

| Rule | Where it is used | Reason |
|---|---|---|
| ON UPDATE CASCADE | All foreign keys | Keys are surrogate numbers that do not change |
| ON DELETE RESTRICT | Employee → Department; Attendance, Leave_Request, Salary and Payroll → Employee; Attendance → Leave_Request; Payroll → Salary; Payroll → User_Login | Attendance, salary and payroll history must never be orphaned or erased. Employees are deactivated, not deleted. |
| ON DELETE CASCADE | User_Login → Employee | A sign-in account is meaningless without its employee |
| ON DELETE SET NULL | Employee.manager_id, Department.head_employee_id, Salary.created_by, Leave_Request.reviewed_by, Attendance.recorded_by | Optional references; the record stays valid if the referenced person is removed |

### 12.3 Constraint inventory (counted from the live database)

| Item | Count |
|---|---|
| Tables | 7 |
| Foreign keys | 14 |
| Unique constraints (besides primary keys) | 12 |
| CHECK constraints | 31 |
| Generated (stored) columns | 5 |
| Indexes added in Phase 3 | 3 |

---
