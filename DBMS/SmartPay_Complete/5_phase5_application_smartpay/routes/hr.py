"""HR/Admin portal. Every route is protected by @hr_required and uses the least-privilege `hr` DB account."""
import csv
import io
from datetime import date, timedelta

from flask import (Blueprint, abort, flash, make_response, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import generate_password_hash

import db
from utils import reports as rpt
from utils.decorators import hr_required
from utils.errors import friendly_error
from utils.validators import (CODE_RE, EMAIL_RE, PAN_RE, PHONE_RE, USERNAME_RE, Validator, like_pattern,
                              password_problem)

bp = Blueprint("hr", __name__, url_prefix="/hr")

GENDERS = ["Male", "Female", "Other"]
ATT_STATUSES = ["Present", "Half Day", "Absent", "On Leave", "Holiday"]
ROLES = ["EMPLOYEE", "HR_ADMIN"]
PAGE_SIZE = 15


def _db_flash(err):
    msg, cat = friendly_error(err)
    flash(msg, cat)


def _departments():
    return db.fetch_all("hr", "SELECT department_id, department_name FROM Department ORDER BY department_name")


def _active_employees():
    return db.fetch_all("hr", """SELECT employee_id, employee_code, CONCAT(first_name, ' ', last_name) AS name
                                   FROM Employee WHERE employment_status = 'Active' ORDER BY employee_code""")


# --------------------------------------------------------------------------- dashboard
@bp.route("/dashboard")
@hr_required
def dashboard():
    try:
        cards = db.fetch_one("hr", """SELECT
            (SELECT COUNT(*) FROM Employee WHERE employment_status = 'Active') AS employees,
            (SELECT COUNT(*) FROM Department) AS departments,
            (SELECT COUNT(*) FROM Leave_Request WHERE status = 'Pending') AS pending_leaves,
            (SELECT COUNT(*) FROM Attendance WHERE attendance_date = CURDATE()
                AND status IN ('Present', 'Half Day')) AS present_today""")
        trend = db.fetch_all("hr", """SELECT pay_year, pay_month, SUM(net_salary) AS net, COUNT(*) AS n
                                        FROM Payroll GROUP BY pay_year, pay_month
                                       ORDER BY pay_year DESC, pay_month DESC LIMIT 6""")[::-1]
        latest = trend[-1] if trend else None
        dept = []
        if latest:
            dept = db.fetch_all("hr", """SELECT d.department_name AS label, SUM(p.net_salary) AS value
                                           FROM Payroll p JOIN Employee e ON e.employee_id = p.employee_id
                                           JOIN Department d ON d.department_id = e.department_id
                                          WHERE p.pay_year = %s AND p.pay_month = %s
                                          GROUP BY d.department_name ORDER BY d.department_name""",
                                (latest["pay_year"], latest["pay_month"]))
        last_att = db.fetch_one("hr", "SELECT MAX(attendance_date) AS d FROM Attendance WHERE attendance_date <= CURDATE()")
        att = []
        if last_att and last_att["d"]:
            ys, ms = last_att["d"].year, last_att["d"].month
            start, end = rpt.month_bounds(ys, ms)
            att = db.fetch_all("hr", """SELECT status AS label, COUNT(*) AS value FROM Attendance
                                         WHERE attendance_date >= %s AND attendance_date < %s
                                         GROUP BY status ORDER BY status""", (start, end))
        pending = db.fetch_all("hr", """SELECT l.leave_id, e.employee_code, CONCAT(e.first_name, ' ', e.last_name) AS name,
                                               l.leave_type, l.start_date, l.end_date, l.total_days
                                          FROM Leave_Request l JOIN Employee e ON e.employee_id = l.employee_id
                                         WHERE l.status = 'Pending' ORDER BY l.start_date LIMIT 5""")
    except db.Error as err:
        _db_flash(err)
        cards, trend, latest, dept, att, pending, last_att = {}, [], None, [], [], [], None
    charts = {
        "trend": {"labels": [f"{date(r['pay_year'], r['pay_month'], 1):%b %Y}" for r in trend],
                  "values": [float(r["net"]) for r in trend]},
        "dept": {"labels": [r["label"] for r in dept], "values": [float(r["value"]) for r in dept]},
        "att": {"labels": [r["label"] for r in att], "values": [int(r["value"]) for r in att]},
    }
    return render_template("hr/dashboard.html", cards=cards, charts=charts, latest=latest, pending=pending,
                           att_month=(f"{last_att['d']:%B %Y}" if last_att and last_att["d"] else None))


# --------------------------------------------------------------------------- employees
@bp.route("/employees")
@hr_required
def employees():
    q = (request.args.get("q") or "").strip()[:60]
    status = request.args.get("status") or ""
    try:
        dept = int(request.args.get("department") or 0)
        page = max(int(request.args.get("page") or 1), 1)
    except ValueError:
        dept, page = 0, 1
    if status not in ("", "Active", "Resigned", "Terminated"):
        status = ""
    params = {"q": q, "like": like_pattern(q), "dept": dept, "status": status}
    where = """WHERE (%(q)s = '' OR CONCAT(e.first_name, ' ', e.last_name) LIKE %(like)s
                      OR e.employee_code LIKE %(like)s OR e.email LIKE %(like)s)
                 AND (%(dept)s = 0 OR e.department_id = %(dept)s)
                 AND (%(status)s = '' OR e.employment_status = %(status)s)"""
    try:
        total = db.fetch_one("hr", f"SELECT COUNT(*) AS n FROM Employee e {where}", params)["n"]
        rows = db.fetch_all("hr", f"""SELECT e.employee_id, e.employee_code, CONCAT(e.first_name, ' ', e.last_name) AS name,
                                             e.email, e.phone, d.department_name, e.designation, e.employment_status,
                                             e.date_of_joining
                                        FROM Employee e JOIN Department d ON d.department_id = e.department_id
                                        {where} ORDER BY e.employee_code LIMIT %(limit)s OFFSET %(offset)s""",
                            {**params, "limit": PAGE_SIZE, "offset": (page - 1) * PAGE_SIZE})
        depts = _departments()
    except db.Error as err:
        _db_flash(err)
        total, rows, depts = 0, [], []
    pages = max((total + PAGE_SIZE - 1) // PAGE_SIZE, 1)
    return render_template("hr/employees.html", rows=rows, depts=depts, q=q, status=status, dept=dept,
                           page=page, pages=pages, total=total)


def _employee_form_context(values=None, errors=None, employee=None):
    try:
        next_code = db.fetch_one("hr", "SELECT COALESCE(MAX(CAST(SUBSTRING(employee_code, 4) AS UNSIGNED)), 0) + 1 AS n FROM Employee")["n"]
        return dict(depts=_departments(), managers=_active_employees(), genders=GENDERS, roles=ROLES,
                    values=values or {}, errors=errors or {}, employee=employee, next_code=f"EMP{int(next_code):03d}")
    except db.Error as err:
        _db_flash(err)
        return dict(depts=[], managers=[], genders=GENDERS, roles=ROLES, values=values or {}, errors=errors or {},
                    employee=employee, next_code="")


def _validate_employee(form, creating):
    v = Validator(form)
    if creating:
        v.text("employee_code", "Employee code", 10, regex=CODE_RE, regex_msg="must look like EMP001", upper=True)
    v.text("first_name", "First name", 50)
    v.text("last_name", "Last name", 50)
    v.text("email", "E-mail", 100, regex=EMAIL_RE, regex_msg="is not a valid e-mail", lower=True)
    v.text("phone", "Phone", 15, regex=PHONE_RE, regex_msg="must be 10 to 15 digits")
    v.choice("gender", "Gender", GENDERS)
    v.date("date_of_birth", "Date of birth", maximum=date.today() - timedelta(days=365 * 16))
    v.text("address", "Address", 255, required=False)
    v.integer("department_id", "Department")
    v.text("designation", "Designation", 80)
    v.integer("manager_id", "Manager", required=False)
    if creating:
        v.date("date_of_joining", "Date of joining", maximum=date.today() + timedelta(days=366),
               minimum=date(1990, 1, 1))
    v.text("pan_number", "PAN", 10, required=False, regex=PAN_RE, regex_msg="must look like ABCDE1234F", upper=True)
    v.text("bank_name", "Bank name", 80)
    v.text("bank_account_number", "Bank account number", 20)
    if creating and v.data.get("date_of_birth") and v.data.get("date_of_joining") \
            and v.data["date_of_birth"] >= v.data["date_of_joining"]:
        v.errors["date_of_joining"] = "Date of joining: must be after the date of birth"
    return v


@bp.route("/employees/new", methods=["GET", "POST"])
@hr_required
def employee_new():
    if request.method == "POST":
        v = _validate_employee(request.form, creating=True)
        want_login = request.form.get("create_login") == "1"
        login = {}
        if want_login:
            lv = Validator(request.form)
            lv.text("username", "Username", 50, regex=USERNAME_RE, regex_msg="use 4-50 lowercase letters, digits, . _ -", lower=True)
            lv.choice("role", "Role", ROLES)
            pw = request.form.get("password") or ""
            if password_problem(pw):
                lv.errors["password"] = "Password: " + password_problem(pw)
            v.errors.update(lv.errors)
            login = {**lv.data, "password": pw}
        salary = {}
        if request.form.get("basic_salary", "").strip():
            sv = Validator(request.form)
            sv.money("basic_salary", "Basic salary", minimum=1)
            sv.money("hra", "HRA", required=False)
            sv.money("special_allowance", "Special allowance", required=False)
            sv.money("other_allowance", "Other allowance", required=False)
            sv.money("pf_percent", "PF %", required=False, maximum=100)
            v.errors.update(sv.errors)
            salary = sv.data
        if v.errors:
            flash("Please correct the highlighted fields.", "danger")
            return render_template("hr/employee_form.html", **_employee_form_context(request.form, v.errors))
        d = v.data
        try:
            with db.transaction("hr") as cur:        # employee + login are saved together or not at all
                cur.execute("""INSERT INTO Employee (employee_code, first_name, last_name, email, phone, gender,
                                 date_of_birth, address, department_id, designation, manager_id, date_of_joining,
                                 pan_number, bank_name, bank_account_number)
                               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                            (d["employee_code"], d["first_name"], d["last_name"], d["email"], d["phone"], d["gender"],
                             d["date_of_birth"], d["address"], d["department_id"], d["designation"], d["manager_id"],
                             d["date_of_joining"], d["pan_number"], d["bank_name"], d["bank_account_number"]))
                new_id = cur.lastrowid
                if want_login:
                    cur.execute("INSERT INTO User_Login (employee_id, username, password_hash, role) VALUES (%s,%s,%s,%s)",
                                (new_id, login["username"], generate_password_hash(login["password"]), login["role"]))
        except db.Error as err:
            _db_flash(err)
            return render_template("hr/employee_form.html", **_employee_form_context(request.form, {}))
        flash(f"Employee {d['employee_code']} created.", "success")
        if salary:
            try:
                db.call("hr", "Update_Salary", (new_id, salary["basic_salary"], salary.get("hra") or 0,
                                                salary.get("special_allowance") or 0, salary.get("other_allowance") or 0,
                                                salary.get("pf_percent") if salary.get("pf_percent") is not None else 12,
                                                d["date_of_joining"], "Joining salary", session["user_id"]))
                flash("Salary structure saved.", "success")
            except db.Error as err:
                msg, _ = friendly_error(err)
                flash(f"Employee was created, but the salary was not saved: {msg} Add it from the Salary page.", "warning")
        return redirect(url_for("hr.employee_detail", employee_id=new_id))
    return render_template("hr/employee_form.html", **_employee_form_context())


@bp.route("/employees/<int:employee_id>")
@hr_required
def employee_detail(employee_id):
    try:
        emp = db.fetch_one("hr", """SELECT e.*, d.department_name, CONCAT(m.first_name, ' ', m.last_name) AS manager_name
                                      FROM Employee e JOIN Department d ON d.department_id = e.department_id
                                      LEFT JOIN Employee m ON m.employee_id = e.manager_id
                                     WHERE e.employee_id = %s""", (employee_id,))
        if not emp:
            abort(404)
        login = db.fetch_one("hr", """SELECT user_id, username, role, is_active, failed_attempts, last_login
                                        FROM User_Login WHERE employee_id = %s""", (employee_id,))
        salary = db.fetch_one("hr", "SELECT * FROM Salary WHERE employee_id = %s AND is_current = 1", (employee_id,))
        payroll = db.fetch_all("hr", """SELECT payroll_id, pay_year, pay_month, gross_salary, net_salary, payment_status
                                          FROM Payroll WHERE employee_id = %s ORDER BY pay_year DESC, pay_month DESC LIMIT 6""",
                               (employee_id,))
        leaves = db.fetch_all("hr", """SELECT leave_type, start_date, end_date, total_days, status FROM Leave_Request
                                        WHERE employee_id = %s ORDER BY start_date DESC LIMIT 5""", (employee_id,))
    except db.Error as err:
        _db_flash(err)
        return redirect(url_for("hr.employees"))
    return render_template("hr/employee_detail.html", emp=emp, login=login, salary=salary, payroll=payroll,
                           leaves=leaves, roles=ROLES)


@bp.route("/employees/<int:employee_id>/edit", methods=["GET", "POST"])
@hr_required
def employee_edit(employee_id):
    try:
        emp = db.fetch_one("hr", "SELECT * FROM Employee WHERE employee_id = %s", (employee_id,))
    except db.Error as err:
        _db_flash(err)
        return redirect(url_for("hr.employees"))
    if not emp:
        abort(404)
    if request.method == "POST":
        v = _validate_employee(request.form, creating=False)
        if v.data.get("manager_id") == employee_id:
            v.errors["manager_id"] = "Manager: an employee cannot be their own manager"
        if v.errors:
            flash("Please correct the highlighted fields.", "danger")
            return render_template("hr/employee_form.html", **_employee_form_context(request.form, v.errors, emp))
        d = v.data
        try:
            db.execute("hr", """UPDATE Employee SET first_name=%s, last_name=%s, email=%s, phone=%s, gender=%s,
                                  date_of_birth=%s, address=%s, department_id=%s, designation=%s, manager_id=%s,
                                  pan_number=%s, bank_name=%s, bank_account_number=%s WHERE employee_id=%s""",
                       (d["first_name"], d["last_name"], d["email"], d["phone"], d["gender"], d["date_of_birth"],
                        d["address"], d["department_id"], d["designation"], d["manager_id"], d["pan_number"],
                        d["bank_name"], d["bank_account_number"], employee_id))
            flash("Employee updated.", "success")
            return redirect(url_for("hr.employee_detail", employee_id=employee_id))
        except db.Error as err:
            _db_flash(err)
    values = request.form if request.method == "POST" else emp
    return render_template("hr/employee_form.html", **_employee_form_context(values, {}, emp))


@bp.route("/employees/<int:employee_id>/status", methods=["POST"])
@hr_required
def employee_status(employee_id):
    """'Delete' for people means deactivate: history (attendance, payroll) must never be erased."""
    action = request.form.get("action")
    try:
        if action == "deactivate":
            v = Validator(request.form)
            v.choice("status", "Status", ["Resigned", "Terminated"])
            v.date("date_of_exit", "Exit date", maximum=date.today())
            if v.errors:
                flash(next(iter(v.errors.values())), "danger")
            else:
                with db.transaction("hr") as cur:
                    cur.execute("UPDATE Employee SET employment_status=%s, date_of_exit=%s WHERE employee_id=%s",
                                (v.data["status"], v.data["date_of_exit"], employee_id))
                    cur.execute("UPDATE User_Login SET is_active = 0 WHERE employee_id = %s", (employee_id,))
                flash("Employee deactivated and their login disabled.", "success")
        elif action == "reactivate":
            with db.transaction("hr") as cur:
                cur.execute("UPDATE Employee SET employment_status='Active', date_of_exit=NULL WHERE employee_id=%s",
                            (employee_id,))
                cur.execute("UPDATE User_Login SET is_active = 1 WHERE employee_id = %s", (employee_id,))
            flash("Employee reactivated.", "success")
        else:
            abort(400)
    except db.Error as err:
        _db_flash(err)
    return redirect(url_for("hr.employee_detail", employee_id=employee_id))


@bp.route("/employees/<int:employee_id>/login", methods=["POST"])
@hr_required
def employee_login(employee_id):
    action = request.form.get("action")
    try:
        if action == "create":
            v = Validator(request.form)
            v.text("username", "Username", 50, regex=USERNAME_RE, regex_msg="use 4-50 lowercase letters, digits, . _ -", lower=True)
            v.choice("role", "Role", ROLES)
            pw = request.form.get("password") or ""
            if password_problem(pw):
                v.errors["password"] = "Password: " + password_problem(pw)
            if v.errors:
                flash(next(iter(v.errors.values())), "danger")
            else:
                db.execute("hr", "INSERT INTO User_Login (employee_id, username, password_hash, role) VALUES (%s,%s,%s,%s)",
                           (employee_id, v.data["username"], generate_password_hash(pw), v.data["role"]))
                flash("Login created.", "success")
        elif action == "unlock":
            db.execute("hr", "UPDATE User_Login SET failed_attempts = 0 WHERE employee_id = %s", (employee_id,))
            flash("Account unlocked.", "success")
        elif action in ("disable", "enable"):
            if employee_id == session.get("employee_id") and action == "disable":
                flash("You cannot disable your own login.", "danger")
            else:
                db.execute("hr", "UPDATE User_Login SET is_active = %s WHERE employee_id = %s",
                           (1 if action == "enable" else 0, employee_id))
                flash("Login enabled." if action == "enable" else "Login disabled.", "success")
        elif action == "role":
            v = Validator(request.form)
            v.choice("role", "Role", ROLES)
            if v.errors or (employee_id == session.get("employee_id") and v.data["role"] != "HR_ADMIN"):
                flash("That role change is not allowed.", "danger")
            else:
                db.execute("hr", "UPDATE User_Login SET role = %s WHERE employee_id = %s", (v.data["role"], employee_id))
                flash("Role updated.", "success")
        elif action == "reset":
            pw = request.form.get("password") or ""
            if password_problem(pw):
                flash(password_problem(pw), "danger")
            else:
                db.execute("hr", "UPDATE User_Login SET password_hash = %s, failed_attempts = 0 WHERE employee_id = %s",
                           (generate_password_hash(pw), employee_id))
                flash("Password reset.", "success")
        else:
            abort(400)
    except db.Error as err:
        _db_flash(err)
    return redirect(url_for("hr.employee_detail", employee_id=employee_id))


# --------------------------------------------------------------------------- departments
@bp.route("/departments")
@hr_required
def departments():
    try:
        rows = db.fetch_all("hr", """SELECT d.department_id, d.department_name, d.location, d.head_employee_id,
                                            CONCAT(h.first_name, ' ', h.last_name) AS head_name,
                                            (SELECT COUNT(*) FROM Employee e WHERE e.department_id = d.department_id
                                                AND e.employment_status = 'Active') AS headcount
                                       FROM Department d LEFT JOIN Employee h ON h.employee_id = d.head_employee_id
                                      ORDER BY d.department_name""")
        people = _active_employees()
    except db.Error as err:
        _db_flash(err)
        rows, people = [], []
    return render_template("hr/departments.html", rows=rows, people=people)


@bp.route("/departments/save", methods=["POST"])
@hr_required
def department_save():
    v = Validator(request.form)
    v.integer("department_id", "Department", required=False)
    v.text("department_name", "Department name", 80)
    v.text("location", "Location", 80, required=False)
    v.integer("head_employee_id", "Head", required=False)
    if v.errors:
        flash(next(iter(v.errors.values())), "danger")
        return redirect(url_for("hr.departments"))
    d = v.data
    try:
        if d["department_id"]:
            db.execute("hr", "UPDATE Department SET department_name=%s, location=%s, head_employee_id=%s WHERE department_id=%s",
                       (d["department_name"], d["location"], d["head_employee_id"], d["department_id"]))
            flash("Department updated.", "success")
        else:
            db.execute("hr", "INSERT INTO Department (department_name, location, head_employee_id) VALUES (%s,%s,%s)",
                       (d["department_name"], d["location"], d["head_employee_id"]))
            flash("Department created.", "success")
    except db.Error as err:
        _db_flash(err)
    return redirect(url_for("hr.departments"))


@bp.route("/departments/<int:department_id>/delete", methods=["POST"])
@hr_required
def department_delete(department_id):
    try:
        rows, _ = db.execute("hr", "DELETE FROM Department WHERE department_id = %s", (department_id,))
        flash("Department deleted." if rows else "Department not found.", "success" if rows else "warning")
    except db.Error as err:
        _db_flash(err)
    return redirect(url_for("hr.departments"))


# --------------------------------------------------------------------------- attendance
@bp.route("/attendance")
@hr_required
def attendance():
    try:
        latest = db.fetch_one("hr", "SELECT MAX(attendance_date) AS d FROM Attendance WHERE attendance_date <= CURDATE()")
        default = (latest or {}).get("d") or date.today()
        v = Validator(request.args)
        d_from = v.date("date_from", "From", required=False) or default
        d_to = v.date("date_to", "To", required=False) or d_from
        if d_to < d_from or (d_to - d_from).days > 92:
            flash("Choose a valid date range of at most 93 days.", "warning")
            d_from, d_to = default, default
        emp = int(request.args.get("employee") or 0) if (request.args.get("employee") or "0").isdigit() else 0
        status = request.args.get("status") or ""
        if status not in [""] + ATT_STATUSES:
            status = ""
        rows = db.fetch_all("hr", """SELECT a.attendance_id, a.employee_id, e.employee_code,
                                            CONCAT(e.first_name, ' ', e.last_name) AS name, a.attendance_date, a.status,
                                            a.check_in_time, a.check_out_time, a.work_hours, a.is_late, a.remarks
                                       FROM Attendance a JOIN Employee e ON e.employee_id = a.employee_id
                                      WHERE a.attendance_date BETWEEN %s AND %s AND (%s = 0 OR a.employee_id = %s)
                                        AND (%s = '' OR a.status = %s)
                                      ORDER BY a.attendance_date DESC, e.employee_code LIMIT 500""",
                            (d_from, d_to, emp, emp, status, status))
        people = _active_employees()
    except db.Error as err:
        _db_flash(err)
        rows, people, d_from, d_to, emp, status = [], [], date.today(), date.today(), 0, ""
    return render_template("hr/attendance.html", rows=rows, people=people, d_from=d_from, d_to=d_to, emp=emp,
                           status=status, statuses=ATT_STATUSES, today=date.today())


@bp.route("/attendance/save", methods=["POST"])
@hr_required
def attendance_save():
    v = Validator(request.form)
    v.integer("attendance_id", "Record", required=False)
    v.integer("employee_id", "Employee")
    v.date("attendance_date", "Date")
    v.choice("status", "Status", ATT_STATUSES)
    v.time("check_in_time", "Check-in")
    v.time("check_out_time", "Check-out")
    v.text("remarks", "Remarks", 150, required=False)
    back = url_for("hr.attendance", date_from=request.form.get("attendance_date", ""))
    if v.errors:
        flash(next(iter(v.errors.values())), "danger")
        return redirect(back)
    d = v.data
    try:
        if d["attendance_id"]:
            db.execute("hr", """UPDATE Attendance SET status=%s, check_in_time=%s, check_out_time=%s, remarks=%s,
                                  recorded_by=%s WHERE attendance_id=%s""",
                       (d["status"], d["check_in_time"], d["check_out_time"], d["remarks"], session["user_id"],
                        d["attendance_id"]))
            flash("Attendance record updated.", "success")
        else:
            db.execute("hr", """INSERT INTO Attendance (employee_id, attendance_date, check_in_time, check_out_time,
                                  status, remarks, recorded_by) VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                       (d["employee_id"], d["attendance_date"], d["check_in_time"], d["check_out_time"], d["status"],
                        d["remarks"], session["user_id"]))
            flash("Attendance record added.", "success")
    except db.Error as err:
        _db_flash(err)
    return redirect(back)


# --------------------------------------------------------------------------- leave approval
@bp.route("/leaves")
@hr_required
def leaves():
    status = request.args.get("status") or ""
    if status not in ("", "Pending", "Approved", "Rejected", "Cancelled"):
        status = ""
    try:
        rows = db.fetch_all("hr", """SELECT l.leave_id, e.employee_code, CONCAT(e.first_name, ' ', e.last_name) AS name,
                                            l.leave_type, l.start_date, l.end_date, l.total_days, l.reason, l.status,
                                            l.applied_on, l.reviewed_on, l.review_remarks, e.employee_id
                                       FROM Leave_Request l JOIN Employee e ON e.employee_id = l.employee_id
                                      WHERE (%s = '' OR l.status = %s)
                                      ORDER BY FIELD(l.status, 'Pending', 'Approved', 'Rejected', 'Cancelled'),
                                               l.start_date DESC LIMIT 300""", (status, status))
    except db.Error as err:
        _db_flash(err)
        rows = []
    return render_template("hr/leaves.html", rows=rows, status=status, my_employee_id=session.get("employee_id"))


@bp.route("/leaves/<int:leave_id>/review", methods=["POST"])
@hr_required
def leave_review(leave_id):
    decision = request.form.get("decision")
    remarks = (request.form.get("remarks") or "").strip()[:255] or None
    if decision not in ("Approved", "Rejected"):
        abort(400)
    try:
        db.call("hr", "Approve_Leave", (leave_id, session["user_id"], decision, remarks))
        flash(f"Leave request {decision.lower()}.", "success")
    except db.Error as err:
        _db_flash(err)
    return redirect(request.referrer if request.referrer and request.referrer.startswith(request.host_url)
                    else url_for("hr.leaves"))


# --------------------------------------------------------------------------- salary structures
@bp.route("/salaries")
@hr_required
def salaries():
    try:
        rows = db.fetch_all("hr", """SELECT e.employee_id, e.employee_code, CONCAT(e.first_name, ' ', e.last_name) AS name,
                                            d.department_name, s.basic_salary, s.hra, s.special_allowance, s.other_allowance,
                                            s.basic_salary + s.hra + s.special_allowance + s.other_allowance AS gross,
                                            s.pf_percent, s.effective_from
                                       FROM Employee e JOIN Department d ON d.department_id = e.department_id
                                       LEFT JOIN Salary s ON s.employee_id = e.employee_id AND s.is_current = 1
                                      WHERE e.employment_status = 'Active' ORDER BY e.employee_code""")
    except db.Error as err:
        _db_flash(err)
        rows = []
    return render_template("hr/salaries.html", rows=rows)


@bp.route("/salaries/<int:employee_id>")
@hr_required
def salary_detail(employee_id):
    try:
        emp = db.fetch_one("hr", """SELECT e.employee_id, e.employee_code, CONCAT(e.first_name, ' ', e.last_name) AS name,
                                           e.designation, e.employment_status, d.department_name
                                      FROM Employee e JOIN Department d ON d.department_id = e.department_id
                                     WHERE e.employee_id = %s""", (employee_id,))
        if not emp:
            abort(404)
        history = db.fetch_all("hr", """SELECT salary_id, basic_salary, hra, special_allowance, other_allowance,
                                               basic_salary + hra + special_allowance + other_allowance AS gross,
                                               pf_percent, effective_from, effective_to, revision_reason
                                          FROM Salary WHERE employee_id = %s ORDER BY effective_from DESC""", (employee_id,))
    except db.Error as err:
        _db_flash(err)
        return redirect(url_for("hr.salaries"))
    return render_template("hr/salary_detail.html", emp=emp, history=history, today=date.today())


@bp.route("/salaries/<int:employee_id>/revise", methods=["POST"])
@hr_required
def salary_revise(employee_id):
    v = Validator(request.form)
    v.money("basic_salary", "Basic salary", minimum=1)
    v.money("hra", "HRA")
    v.money("special_allowance", "Special allowance")
    v.money("other_allowance", "Other allowance")
    v.money("pf_percent", "PF %", maximum=100)
    v.date("effective_from", "Effective from", minimum=date(2000, 1, 1))
    v.text("revision_reason", "Reason", 100)
    if v.errors:
        flash(next(iter(v.errors.values())), "danger")
    else:
        d = v.data
        try:
            db.call("hr", "Update_Salary", (employee_id, d["basic_salary"], d["hra"], d["special_allowance"],
                                            d["other_allowance"], d["pf_percent"], d["effective_from"],
                                            d["revision_reason"], session["user_id"]))
            flash("Salary structure revised. The previous structure was closed, not overwritten.", "success")
        except db.Error as err:
            _db_flash(err)
    return redirect(url_for("hr.salary_detail", employee_id=employee_id))


# --------------------------------------------------------------------------- payroll
@bp.route("/payroll")
@hr_required
def payroll():
    year, month, err = rpt.read_period(request.args)
    if err:
        flash(err, "warning")
    try:
        rows = db.fetch_all("hr", """SELECT p.payroll_id, e.employee_code, CONCAT(e.first_name, ' ', e.last_name) AS name,
                                            d.department_name, p.total_working_days, p.days_present, p.paid_leave_days,
                                            p.lop_days, p.gross_salary, p.tax_deduction, p.pf_deduction, p.other_deduction,
                                            p.net_salary, p.payment_status, p.payment_date
                                       FROM Payroll p JOIN Employee e ON e.employee_id = p.employee_id
                                       JOIN Department d ON d.department_id = e.department_id
                                      WHERE p.pay_year = %s AND p.pay_month = %s ORDER BY e.employee_code""", (year, month))
    except db.Error as e:
        _db_flash(e)
        rows = []
    totals = {k: sum(r[k] for r in rows) for k in ("gross_salary", "tax_deduction", "pf_deduction", "other_deduction", "net_salary")}
    month_end = rpt.last_day(year, month)
    return render_template("hr/payroll.html", rows=rows, year=year, month=month, totals=totals,
                           can_generate=month_end < date.today(), period=f"{date(year, month, 1):%B %Y}",
                           pending=sum(1 for r in rows if r["payment_status"] == "Generated"), today=date.today())


@bp.route("/payroll/generate", methods=["POST"])
@hr_required
def payroll_generate():
    year, month, err = rpt.read_period(request.form)
    if err:
        flash(err, "danger")
        return redirect(url_for("hr.payroll"))
    try:
        _, out = db.call("hr", "Generate_Payroll", (month, year, session["user_id"]), out_vars=("created", "skipped"))
        flash(f"Payroll for {date(year, month, 1):%B %Y}: {out['created']} payslip(s) created, "
              f"{out['skipped']} already existed.", "success" if out["created"] else "info")
    except db.Error as e:
        _db_flash(e)
    return redirect(url_for("hr.payroll", year=year, month=month))


@bp.route("/payroll/mark-paid", methods=["POST"])
@hr_required
def payroll_mark_paid():
    year, month, _ = rpt.read_period(request.form)
    ids = []
    for raw in request.form.getlist("payroll_id"):
        if raw.isdigit():
            ids.append(int(raw))
    v = Validator(request.form)
    v.date("payment_date", "Payment date", maximum=date.today(), minimum=date(2000, 1, 1))
    v.choice("payment_mode", "Payment mode", ["Bank Transfer", "Cheque", "Cash"])
    if not ids:
        flash("Select at least one payslip.", "warning")
    elif v.errors:
        flash(next(iter(v.errors.values())), "danger")
    else:
        marks = ",".join(["%s"] * len(ids))
        try:
            n, _ = db.execute("hr", f"""UPDATE Payroll SET payment_status = 'Paid', payment_date = %s, payment_mode = %s
                                         WHERE payroll_id IN ({marks}) AND payment_status = 'Generated'""",
                              (v.data["payment_date"], v.data["payment_mode"], *ids))
            flash(f"{n} payslip(s) marked as paid.", "success" if n else "warning")
        except db.Error as e:
            _db_flash(e)
    return redirect(url_for("hr.payroll", year=year, month=month))


@bp.route("/payroll/<int:payroll_id>/slip")
@hr_required
def payroll_slip(payroll_id):
    try:
        slip = db.fetch_one("hr", """SELECT p.payroll_id AS slip_no, e.employee_code,
                    CONCAT(e.first_name, ' ', e.last_name) AS employee_name, e.designation, d.department_name,
                    p.pay_month, p.pay_year, p.total_working_days, p.days_present, p.paid_leave_days, p.lop_days,
                    s.basic_salary, s.hra, s.special_allowance, s.other_allowance,
                    s.basic_salary + s.hra + s.special_allowance + s.other_allowance AS gross_structure,
                    s.basic_salary + s.hra + s.special_allowance + s.other_allowance - p.gross_salary AS loss_of_pay_amount,
                    p.gross_salary AS earned_gross, p.pf_deduction, p.tax_deduction, p.other_deduction AS professional_tax,
                    p.net_salary, p.payment_status, p.payment_date
               FROM Payroll p JOIN Employee e ON e.employee_id = p.employee_id
               JOIN Department d ON d.department_id = e.department_id JOIN Salary s ON s.salary_id = p.salary_id
              WHERE p.payroll_id = %s""", (payroll_id,))
    except db.Error as err:
        _db_flash(err)
        return redirect(url_for("hr.payroll"))
    if not slip:
        abort(404)
    return render_template("shared/slip.html", slip=slip, back=url_for("hr.payroll", year=slip["pay_year"], month=slip["pay_month"]))


# --------------------------------------------------------------------------- reports
@bp.route("/reports")
@hr_required
def reports_index():
    return render_template("hr/reports_index.html", reports=rpt.REPORTS)


@bp.route("/reports/<slug>")
@hr_required
def report(slug):
    spec = rpt.REPORTS.get(slug)
    if not spec:
        abort(404)
    params, shown, err, labels = rpt.build(slug, request.args)
    if err:
        flash(err, "warning")
    try:
        rows = db.fetch_all("hr", spec["sql"], params)
    except db.Error as e:
        _db_flash(e)
        rows = []
    columns = list(rows[0].keys()) if rows else []
    rename = {c: rpt.display_name(c) for c in columns}
    if labels:                                   # make the 3-month columns readable
        rename.update({"Month 1 pct": f"{labels[0]} %", "Month 2 pct": f"{labels[1]} %", "Month 3 pct": f"{labels[2]} %"})
    rows = [{rename[k]: v for k, v in r.items()} for r in rows]
    columns = [rename[c] for c in columns]
    if request.args.get("format") == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(columns)
        for r in rows:
            writer.writerow(["" if r[c] is None else r[c] for c in columns])
        resp = make_response(buf.getvalue())
        resp.headers["Content-Type"] = "text/csv; charset=utf-8"
        resp.headers["Content-Disposition"] = f"attachment; filename=smartpay-{slug}.csv"
        return resp
    return render_template("hr/report.html", spec=spec, slug=slug, rows=rows, columns=columns, shown=shown,
                           years=list(range(date.today().year - 3, date.today().year + 1)))
