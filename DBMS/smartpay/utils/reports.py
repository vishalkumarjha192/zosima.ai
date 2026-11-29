"""HR report catalogue: the eight Phase 3 reports as parameterized queries.

The SQL text contains NO literal percent signs (drivers treat them differently): date/time format
strings are passed as bound parameters and "%" in column titles is added when the page is drawn
(columns are named "... pct" here).
"""
from datetime import date

from utils.validators import Validator


def previous_month(today=None):
    today = today or date.today()
    return (today.year - 1, 12) if today.month == 1 else (today.year, today.month - 1)


def month_bounds(year, month):
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return start, end


def last_day(year, month):
    from datetime import timedelta
    return month_bounds(year, month)[1] - timedelta(days=1)


def shift_month(year, month, delta):
    idx = year * 12 + (month - 1) + delta
    return idx // 12, idx % 12 + 1


def read_period(args):
    """Return (year, month, errors) from query args with defaults = previous month."""
    dy, dm = previous_month()
    try:
        year = int(args.get("year") or dy)
        month = int(args.get("month") or dm)
    except ValueError:
        return dy, dm, "Year and month must be numbers."
    if not (2000 <= year <= 2100 and 1 <= month <= 12):
        return dy, dm, "Year or month is out of range."
    return year, month, None


def params_month(args):
    year, month, err = read_period(args)
    start, nxt = month_bounds(year, month)
    return {"year": year, "month": month, "month_start": start, "month_end": last_day(year, month)}, \
        {"year": year, "month": month}, err


def params_month_dept(args):
    return params_month(args)


def params_year(args):
    dy, _ = previous_month()
    try:
        year = int(args.get("year") or dy)
    except ValueError:
        return {"year": dy}, {"year": dy}, "Year must be a number."
    if not 2000 <= year <= 2100:
        return {"year": dy}, {"year": dy}, "Year is out of range."
    return {"year": year}, {"year": year}, None


def params_range(args, extra=None):
    y, m = previous_month()
    d_from, d_to = date(*shift_month(y, m, -2), 1), last_day(y, m)
    v = Validator(args)
    f = v.date("date_from", "From date", required=False) or d_from
    t = v.date("date_to", "To date", required=False) or d_to
    err = next(iter(v.errors.values()), None)
    if f > t:
        err, f, t = "From date cannot be after the To date.", d_from, d_to
    params = {"date_from": f, "date_to": t}
    shown = {"date_from": f.isoformat(), "date_to": t.isoformat()}
    for key, default in (extra or {}).items():
        try:
            val = int(args.get(key) or default)
            val = max(1, min(val, 366))
        except ValueError:
            val = default
        params[key] = val
        shown[key] = val
    return params, shown, err


def params_three_months(args):
    year, month, err = read_period(args)
    (y1, m1), (y2, m2) = shift_month(year, month, -2), shift_month(year, month, -1)
    params = {"y1": y1, "m1": m1, "y2": y2, "m2": m2, "y3": year, "m3": month,
              "cutoff": last_day(y1, m1)}
    labels = [f"{date(y, m, 1):%b %Y}" for y, m in ((y1, m1), (y2, m2), (year, month))]
    return params, {"year": year, "month": month}, err, labels


REPORTS = {
    "monthly-attendance": {
        "title": "Monthly attendance summary", "icon": "calendar-check", "kind": "month",
        "help": "Present, half-day, absent, leave and late counts for every employee in one month.",
        "sql": """
SELECT e.employee_code AS `Code`, CONCAT(e.first_name, ' ', e.last_name) AS `Employee`, d.department_name AS `Department`,
       COALESCE(SUM(a.status = 'Present'), 0) AS `Present`, COALESCE(SUM(a.status = 'Half Day'), 0) AS `Half day`,
       COALESCE(SUM(a.status = 'Absent'), 0) AS `Absent`, COALESCE(SUM(a.status = 'On Leave'), 0) AS `On leave`,
       COALESCE(SUM(a.status = 'Holiday'), 0) AS `Holidays`, COALESCE(SUM(a.is_late), 0) AS `Late marks`,
       ROUND(AVG(a.work_hours), 2) AS `Avg hours`,
       Calculate_Attendance_Percentage(e.employee_id, %(month)s, %(year)s) AS `Attendance pct`
  FROM Employee e
  JOIN Department d ON d.department_id = e.department_id
  LEFT JOIN Attendance a ON a.employee_id = e.employee_id
        AND a.attendance_date BETWEEN %(month_start)s AND %(month_end)s
 WHERE e.date_of_joining <= %(month_end)s AND (e.date_of_exit IS NULL OR e.date_of_exit >= %(month_start)s)
 GROUP BY e.employee_id, e.employee_code, e.first_name, e.last_name, d.department_name
 ORDER BY d.department_name, e.employee_code""",
    },
    "late-marks": {
        "title": "Employee late-marks report", "icon": "alarm", "kind": "range", "extra": {"min_late": 1},
        "help": "Employees with check-ins after 09:30 in a date range (set the minimum number of late marks).",
        "sql": """
SELECT e.employee_code AS `Code`, CONCAT(e.first_name, ' ', e.last_name) AS `Employee`, d.department_name AS `Department`,
       COUNT(*) AS `Late marks`,
       ROUND(100 * COUNT(*) / (SELECT COUNT(*) FROM Attendance x WHERE x.employee_id = e.employee_id
             AND x.attendance_date BETWEEN %(date_from)s AND %(date_to)s AND x.status IN ('Present', 'Half Day')), 1) AS `Late pct of days`,
       TIME_FORMAT(SEC_TO_TIME(AVG(TIME_TO_SEC(a.check_in_time))), %(fmt_hm)s) AS `Avg late check-in`,
       MAX(TIME_TO_SEC(a.check_in_time) - TIME_TO_SEC('09:30:00')) DIV 60 AS `Worst (min late)`,
       MAX(a.attendance_date) AS `Last late date`
  FROM Attendance a
  JOIN Employee e ON e.employee_id = a.employee_id
  JOIN Department d ON d.department_id = e.department_id
 WHERE a.is_late = 1 AND a.attendance_date BETWEEN %(date_from)s AND %(date_to)s
 GROUP BY e.employee_id, e.employee_code, e.first_name, e.last_name, d.department_name
HAVING COUNT(*) >= %(min_late)s
 ORDER BY `Late marks` DESC, e.employee_code""",
    },
    "department-expenditure": {
        "title": "Department-wise salary expenditure", "icon": "building", "kind": "month",
        "help": "Gross, deductions and net pay per department for one payroll month, with a company total.",
        "sql": """
SELECT IF(GROUPING(d.department_name) = 1, 'TOTAL', d.department_name) AS `Department`,
       COUNT(*) AS `Employees paid`, SUM(p.gross_salary) AS `Gross`, SUM(p.tax_deduction) AS `Tax`,
       SUM(p.pf_deduction) AS `PF`, SUM(p.other_deduction) AS `Prof. tax`, SUM(p.net_salary) AS `Net`,
       ROUND(AVG(p.net_salary), 2) AS `Avg net`,
       ROUND(100 * SUM(p.net_salary) / (SELECT SUM(net_salary) FROM Payroll
             WHERE pay_year = %(year)s AND pay_month = %(month)s), 1) AS `Share of net pct`
  FROM Payroll p
  JOIN Employee e ON e.employee_id = p.employee_id
  JOIN Department d ON d.department_id = e.department_id
 WHERE p.pay_year = %(year)s AND p.pay_month = %(month)s
 GROUP BY d.department_name WITH ROLLUP""",
    },
    "payroll-summary": {
        "title": "Monthly payroll summary", "icon": "cash-stack", "kind": "year",
        "help": "Payslips, totals, paid and pending amounts and month-on-month change for a year.",
        "sql": """
SELECT DATE_FORMAT(MAKEDATE(p.pay_year, 1) + INTERVAL (p.pay_month - 1) MONTH, %(fmt_my)s) AS `Period`,
       COUNT(*) AS `Payslips`, SUM(p.gross_salary) AS `Gross`,
       SUM(p.tax_deduction + p.pf_deduction + p.other_deduction) AS `Deductions`, SUM(p.net_salary) AS `Net`,
       SUM(CASE WHEN p.payment_status = 'Paid' THEN p.net_salary ELSE 0 END) AS `Net paid`,
       SUM(CASE WHEN p.payment_status = 'Generated' THEN p.net_salary ELSE 0 END) AS `Net pending`,
       ROUND(SUM(p.lop_days), 1) AS `LOP days`,
       ROUND(100 * (SUM(p.net_salary) - LAG(SUM(p.net_salary)) OVER (ORDER BY p.pay_month))
             / LAG(SUM(p.net_salary)) OVER (ORDER BY p.pay_month), 2) AS `Change pct`
  FROM Payroll p WHERE p.pay_year = %(year)s
 GROUP BY p.pay_year, p.pay_month ORDER BY p.pay_month""",
    },
    "leave-utilization": {
        "title": "Leave utilization", "icon": "calendar2-week", "kind": "year",
        "help": "Approved and pending leave days per employee and leave type against the yearly quota.",
        "sql": """
SELECT e.employee_code AS `Code`, CONCAT(e.first_name, ' ', e.last_name) AS `Employee`, l.leave_type AS `Leave type`,
       SUM(CASE WHEN l.status = 'Approved' THEN l.total_days ELSE 0 END) AS `Used`,
       SUM(CASE WHEN l.status = 'Pending' THEN l.total_days ELSE 0 END) AS `Pending`,
       Get_Leave_Quota(l.leave_type) AS `Yearly quota`,
       Get_Leave_Quota(l.leave_type) - SUM(CASE WHEN l.status = 'Approved' THEN l.total_days ELSE 0 END) AS `Remaining`,
       ROUND(100 * SUM(CASE WHEN l.status = 'Approved' THEN l.total_days ELSE 0 END) / Get_Leave_Quota(l.leave_type), 1) AS `Used pct`
  FROM Leave_Request l JOIN Employee e ON e.employee_id = l.employee_id
 WHERE l.start_date >= MAKEDATE(%(year)s, 1) AND l.start_date < MAKEDATE(%(year)s + 1, 1)
   AND l.status IN ('Approved', 'Pending')
 GROUP BY e.employee_id, e.employee_code, e.first_name, e.last_name, l.leave_type
HAVING `Used` > 0 OR `Pending` > 0
 ORDER BY `Used` DESC, e.employee_code""",
    },
    "attendance-percentage": {
        "title": "Employee attendance percentage", "icon": "graph-up", "kind": "three_months",
        "help": "Attendance % for the selected month and the two before it, with rating and rank in department.",
        "sql": """
SELECT t.employee_code AS `Code`, t.employee AS `Employee`, t.department_name AS `Department`,
       t.p1 AS `Month 1 pct`, t.p2 AS `Month 2 pct`, t.p3 AS `Month 3 pct`,
       ROUND((t.p1 + t.p2 + t.p3) / 3, 2) AS `Average pct`,
       CASE WHEN (t.p1 + t.p2 + t.p3) / 3 >= 95 THEN 'Excellent' WHEN (t.p1 + t.p2 + t.p3) / 3 >= 90 THEN 'Good'
            WHEN (t.p1 + t.p2 + t.p3) / 3 >= 80 THEN 'Needs improvement' ELSE 'Critical' END AS `Rating`,
       RANK() OVER (PARTITION BY t.department_name ORDER BY (t.p1 + t.p2 + t.p3) DESC) AS `Rank in dept`
  FROM (SELECT e.employee_code, CONCAT(e.first_name, ' ', e.last_name) AS employee, d.department_name,
               Calculate_Attendance_Percentage(e.employee_id, %(m1)s, %(y1)s) AS p1,
               Calculate_Attendance_Percentage(e.employee_id, %(m2)s, %(y2)s) AS p2,
               Calculate_Attendance_Percentage(e.employee_id, %(m3)s, %(y3)s) AS p3
          FROM Employee e JOIN Department d ON d.department_id = e.department_id
         WHERE e.date_of_joining <= %(cutoff)s) t
 ORDER BY t.department_name, `Rank in dept`""",
    },
    "excessive-absences": {
        "title": "Employees with excessive absences", "icon": "person-x", "kind": "range", "extra": {"threshold": 3},
        "help": "Employee-months with at least N absence days (absent = 1, half day = 0.5), compared with the company average.",
        "sql": """
SELECT e.employee_code AS `Code`, CONCAT(e.first_name, ' ', e.last_name) AS `Employee`, d.department_name AS `Department`,
       DATE_FORMAT(a.attendance_date, %(fmt_my)s) AS `Month`, SUM(a.status = 'Absent') AS `Absent days`,
       SUM(a.status = 'Half Day') AS `Half days`,
       SUM(a.status = 'Absent') + 0.5 * SUM(a.status = 'Half Day') AS `Absence days`,
       (SELECT ROUND(AVG(m.absence), 2) FROM (
            SELECT SUM(x.status = 'Absent') + 0.5 * SUM(x.status = 'Half Day') AS absence FROM Attendance x
             WHERE x.attendance_date BETWEEN %(date_from)s AND %(date_to)s
             GROUP BY x.employee_id, YEAR(x.attendance_date), MONTH(x.attendance_date)) m) AS `Company avg`
  FROM Attendance a
  JOIN Employee e ON e.employee_id = a.employee_id
  JOIN Department d ON d.department_id = e.department_id
 WHERE a.attendance_date BETWEEN %(date_from)s AND %(date_to)s AND a.status IN ('Absent', 'Half Day')
 GROUP BY e.employee_id, e.employee_code, e.first_name, e.last_name, d.department_name,
          YEAR(a.attendance_date), MONTH(a.attendance_date), DATE_FORMAT(a.attendance_date, %(fmt_my)s)
HAVING `Absence days` >= %(threshold)s
 ORDER BY `Absence days` DESC, e.employee_code, MIN(a.attendance_date)""",
    },
}


FORMATS = {"fmt_my": "%b %Y", "fmt_hm": "%H:%i"}      # passed as parameters, never written inside SQL text


def build(slug, args):
    """Return (params, shown_filters, error, extra_labels) for a report."""
    rep = REPORTS[slug]
    kind = rep["kind"]
    labels = None
    if kind == "month":
        p, s, err = params_month(args)
    elif kind == "year":
        p, s, err = params_year(args)
    elif kind == "range":
        p, s, err = params_range(args, rep.get("extra"))
    else:
        p, s, err, labels = params_three_months(args)
    return {**p, **FORMATS}, s, err, labels


def display_name(column):
    """Column titles: 'Attendance pct' is shown as 'Attendance %'."""
    return column.replace(" pct", " %")
