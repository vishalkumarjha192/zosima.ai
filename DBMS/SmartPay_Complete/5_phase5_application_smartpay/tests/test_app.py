"""SmartPay Phase 5 test suite: authentication, RBAC, ownership (IDOR), validation, workflows, reports.

Run:  pytest            (needs the MySQL database from database/*.sql and the .env settings)
"""
import html as htmllib
import re
from datetime import date, timedelta

import pytest

from conftest import EMP_PASSWORD, HR_PASSWORD, csrf_token, login, one, post, sql

ORIGINAL_ROHAN_HASH = None


def text(resp):
    return htmllib.unescape(resp.get_data(as_text=True))


def url_for_rule(rule):
    return re.sub(r"<[^>]+>", "1", rule.rule)


def rules(app, prefix=None):
    for r in app.url_map.iter_rules():
        if r.endpoint == "static":
            continue
        if prefix is None or r.endpoint.startswith(prefix):
            yield r


# =============================================================== 1. authentication
def test_login_page_is_public(app):
    r = app.test_client().get("/login")
    assert r.status_code == 200 and "Sign in" in text(r)


def test_hr_login_goes_to_hr_dashboard(app):
    c = app.test_client()
    r = c.post("/login", data={"username": "neha.sharma", "password": HR_PASSWORD, "csrf_token": csrf_token(c)})
    assert r.status_code == 302 and r.headers["Location"].endswith("/hr/dashboard")


def test_employee_login_goes_to_employee_dashboard(app):
    c = app.test_client()
    r = c.post("/login", data={"username": "priya.nair", "password": EMP_PASSWORD, "csrf_token": csrf_token(c)})
    assert r.status_code == 302 and r.headers["Location"].endswith("/employee/dashboard")


def test_wrong_password_and_unknown_user_get_the_same_message(app):
    msgs = []
    for user, pw in (("priya.nair", "wrong-password-1"), ("no.such.user", "whatever123")):
        c = app.test_client()
        r = post(c, "/login", {"username": user, "password": pw})
        msgs.append(re.search(r'alert-danger[^>]*>\s*([^<]+)', r.get_data(as_text=True)).group(1).strip())
        assert c.get("/hr/dashboard").status_code == 302          # still not signed in
    assert msgs[0] == msgs[1] == "Invalid username or password."
    sql("UPDATE User_Login SET failed_attempts = 0 WHERE username = 'priya.nair'", fetch=False)


def test_account_locks_after_five_failures_and_hr_can_unlock(app, hr):
    try:
        for _ in range(5):
            post(app.test_client(), "/login", {"username": "ananya.das", "password": "bad-password-1"})
        assert one("SELECT failed_attempts FROM User_Login WHERE username='ananya.das'")["failed_attempts"] == 5
        r = post(app.test_client(), "/login", {"username": "ananya.das", "password": EMP_PASSWORD})
        assert "locked" in text(r).lower()                                 # correct password, but locked
        emp_id = one("SELECT employee_id FROM User_Login WHERE username='ananya.das'")["employee_id"]
        post(hr, f"/hr/employees/{emp_id}/login", {"action": "unlock"})
        assert login(app, "ananya.das", EMP_PASSWORD)                       # works again
    finally:
        sql("UPDATE User_Login SET failed_attempts = 0, last_login = NULL WHERE username='ananya.das'", fetch=False)


def test_logout_needs_post_and_clears_session(app, priya):
    assert priya.get("/logout").status_code == 405
    r = post(priya, "/logout")
    assert "signed out" in text(r)
    assert priya.get("/employee/dashboard").status_code == 302


def test_session_cookie_is_httponly_and_samesite(app):
    c = app.test_client()
    r = c.post("/login", data={"username": "priya.nair", "password": EMP_PASSWORD, "csrf_token": csrf_token(c)})
    cookie = r.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie


@pytest.mark.parametrize("payload", ["' OR '1'='1", "admin' -- ", "x'; DROP TABLE Employee; --",
                                     "priya.nair' OR username LIKE '%", '" OR ""="'])
def test_login_sql_injection_attempts_fail(app, payload):
    c = app.test_client()
    post(c, "/login", {"username": payload, "password": payload})
    assert c.get("/employee/dashboard").status_code == 302
    assert one("SELECT COUNT(*) AS n FROM Employee")["n"] >= 12


def test_post_without_csrf_token_is_rejected(app, hr):
    before = one("SELECT COUNT(*) AS n FROM Payroll")["n"]
    r = hr.post("/hr/payroll/generate", data={"month": 10, "year": 2026})
    assert r.status_code in (303, 400)
    assert one("SELECT COUNT(*) AS n FROM Payroll")["n"] == before
    anon = app.test_client()
    assert anon.post("/login", data={"username": "priya.nair", "password": EMP_PASSWORD}).status_code in (303, 400)


def test_change_password_flow(app):
    global ORIGINAL_ROHAN_HASH
    ORIGINAL_ROHAN_HASH = one("SELECT password_hash FROM User_Login WHERE username='rohan.mehta'")["password_hash"]
    try:
        c = login(app, "rohan.mehta", EMP_PASSWORD)
        bad = post(c, "/account/password", {"old_password": "wrong", "new_password": "NewPass123", "confirm_password": "NewPass123"})
        assert "current password is not correct" in text(bad)
        weak = post(c, "/account/password", {"old_password": EMP_PASSWORD, "new_password": "short", "confirm_password": "short"})
        assert "at least 8" in text(weak)
        ok = post(c, "/account/password", {"old_password": EMP_PASSWORD, "new_password": "NewPass123", "confirm_password": "NewPass123"})
        assert "Password changed" in text(ok)
        stored = one("SELECT password_hash FROM User_Login WHERE username='rohan.mehta'")["password_hash"]
        assert stored != "NewPass123" and "NewPass123" not in stored
        assert login(app, "rohan.mehta", "NewPass123")
        c2 = app.test_client()
        post(c2, "/login", {"username": "rohan.mehta", "password": EMP_PASSWORD})
        assert c2.get("/employee/dashboard").status_code == 302          # old password no longer works
    finally:
        sql("UPDATE User_Login SET password_hash=%s, failed_attempts=0, last_login=NULL WHERE username='rohan.mehta'",
            (ORIGINAL_ROHAN_HASH,), fetch=False)


# =============================================================== 2. RBAC on every route
PUBLIC = {"auth.login", "auth.health"}


def test_every_route_requires_login(app):
    anon = app.test_client()
    checked = 0
    for r in rules(app):
        if r.endpoint in PUBLIC:
            continue
        url = url_for_rule(r)
        methods = r.methods - {"HEAD", "OPTIONS"}
        resp = anon.get(url) if "GET" in methods else anon.post(url, data={"csrf_token": csrf_token(anon)})
        assert resp.status_code in (302, 303) and "/login" in resp.headers["Location"], f"{r.endpoint} is not protected"
        checked += 1
    expected = len([r for r in rules(app) if r.endpoint not in PUBLIC])
    assert checked == expected and checked > 0


def test_every_protected_view_declares_its_role(app):
    for r in rules(app):
        if r.endpoint in PUBLIC:
            continue
        fn = app.view_functions[r.endpoint]
        expected = "hr" if r.endpoint.startswith("hr.") else "login"
        if r.endpoint in ("auth.index", "auth.logout"):
            continue                                 # redirect-only / sign-out
        assert getattr(fn, "rbac", None) == expected, f"{r.endpoint} lacks @{expected}_required"


def test_employee_gets_403_on_every_hr_route(app, priya):
    count = 0
    for r in rules(app, "hr."):
        url = url_for_rule(r)
        methods = r.methods - {"HEAD", "OPTIONS"}
        resp = priya.get(url) if "GET" in methods else priya.post(url, data={"csrf_token": csrf_token(priya)})
        assert resp.status_code == 403, f"{r.endpoint} allowed an employee"
        count += 1
    assert count == len(list(rules(app, 'hr.'))) and count > 0


def test_hr_user_can_open_own_self_service_pages(app, hr):
    for url in ("/employee/dashboard", "/employee/profile", "/employee/attendance", "/employee/leaves", "/employee/slips"):
        assert hr.get(url).status_code == 200


def test_employee_cannot_run_hr_actions_and_nothing_changes(app, priya, baseline):
    before = one(baseline[1])
    for url, data in (("/hr/payroll/generate", {"month": 10, "year": 2026}),
                      ("/hr/leaves/12/review", {"decision": "Approved"}),
                      ("/hr/salaries/5/revise", {"basic_salary": 99999, "effective_from": "2027-01-01"}),
                      ("/hr/employees/5/status", {"action": "deactivate", "status": "Resigned", "date_of_exit": "2026-11-01"}),
                      ("/hr/payroll/mark-paid", {"payroll_id": 1, "payment_date": "2026-11-01", "payment_mode": "Cash"})):
        assert post(priya, url, data, follow=False).status_code == 403
    assert one(baseline[1]) == before


# =============================================================== 3. ownership (cannot see other people's data)
def test_employee_slip_is_always_own_even_with_tampered_parameters(app, priya):
    page = text(priya.get("/employee/slips/2026/9"))
    assert "Priya Nair" in page and "EMP004" in page and "Rohan" not in page and "EMP005" not in page
    tampered = text(priya.get("/employee/slips/2026/9?employee_id=5&user_id=5&payroll_id=20"))
    assert "Priya Nair" in tampered and "Rohan" not in tampered


def test_employee_slip_for_month_without_payroll_is_404(app, priya):
    assert priya.get("/employee/slips/2026/11").status_code == 404
    assert priya.get("/employee/slips/1999/1").status_code == 404


def test_employee_lists_contain_only_own_records(app, priya):
    slips = text(priya.get("/employee/slips"))
    assert slips.count("View slip") == 3
    leaves = text(priya.get("/employee/leaves"))
    assert "Year-end vacation" in leaves and "Medical appointment" not in leaves and "Personal errand" not in leaves
    att = priya.get("/employee/attendance?date_from=2026-09-01&date_to=2026-09-30")
    assert att.get_data(as_text=True).count("<tr>") - 1 == 22          # her 22 September weekdays only


def test_employee_cannot_open_hr_pages_or_other_slips_by_url(app, priya):
    for url in ("/hr/employees/5", "/hr/payroll/20/slip", "/hr/salaries/5", "/hr/reports/monthly-attendance"):
        assert priya.get(url).status_code == 403


def test_employee_cannot_cancel_someone_elses_leave(app, rohan):
    r = post(rohan, "/employee/leaves/14/cancel")                # leave 14 belongs to Priya
    assert "Only your own pending leave requests can be cancelled" in text(r)
    assert one("SELECT status FROM Leave_Request WHERE leave_id = 14")["status"] == "Pending"


# =============================================================== 4. HR: employees and departments
def test_dashboard_cards_and_charts(app, hr):
    page = text(hr.get("/hr/dashboard"))
    assert "Active employees" in page and "Pending leave requests" in page and "trendChart" in page
    assert "const charts" in page


def test_employee_search_and_filters(app, hr):
    page = text(hr.get("/hr/employees?q=priya"))
    assert "Priya Nair" in page and "Rohan Mehta" not in page
    dept1 = text(hr.get("/hr/employees?department=1"))            # Engineering only (Neha's name is in the sidebar, so test Rahul)
    assert "Rohan Mehta" in dept1 and "Rahul Verma" not in dept1
    assert "No employees match" in text(hr.get("/hr/employees?status=Resigned"))
    assert hr.get("/hr/employees?page=abc&department=x").status_code == 200


def test_employee_search_is_safe_against_sql_injection_and_wildcards(app, hr):
    page = text(hr.get("/hr/employees?q=" + "'; DROP TABLE Employee; --"))
    assert "No employees match" in page
    assert one("SELECT COUNT(*) AS n FROM Employee")["n"] >= 12
    assert "No employees match" in text(hr.get("/hr/employees?q=%25"))      # a literal % is not a wildcard


NEW_EMP = {"employee_code": "EMP990", "first_name": "Test", "last_name": "Person", "email": "test.person990@smartpay.example",
           "phone": "9810000990", "gender": "Other", "date_of_birth": "1998-04-04", "address": "Pune",
           "department_id": "1", "designation": "QA Engineer", "date_of_joining": "2026-06-01",
           "pan_number": "ZZZZZ9990Z", "bank_name": "SBI", "bank_account_number": "31245679990"}


def test_employee_crud_login_and_deactivation_lifecycle(app, hr):
    try:
        form = dict(NEW_EMP, create_login="1", username="test.person990", password="TempPass9", role="EMPLOYEE",
                    basic_salary="40000", hra="16000", special_allowance="8000", other_allowance="1000", pf_percent="12")
        r = post(hr, "/hr/employees/new", form)
        assert "EMP990 created" in text(r) and "Salary structure saved" in text(r)
        emp = one("SELECT * FROM Employee WHERE employee_code='EMP990'")
        login_row = one("SELECT password_hash, role FROM User_Login WHERE employee_id=%s", (emp["employee_id"],))
        assert login_row["password_hash"] != "TempPass9" and login_row["password_hash"].split(":")[0] in ("scrypt", "pbkdf2")
        sal = one("SELECT effective_from, basic_salary FROM Salary WHERE employee_id=%s", (emp["employee_id"],))
        assert str(sal["effective_from"]) == "2026-06-01" and float(sal["basic_salary"]) == 40000
        # the new person can sign in
        assert login(app, "test.person990", "TempPass9")
        # read + update
        assert "Test Person" in text(hr.get(f"/hr/employees/{emp['employee_id']}"))
        edit = dict(NEW_EMP, designation="Senior QA Engineer")
        edit.pop("employee_code"); edit.pop("date_of_joining")
        assert "Employee updated" in text(post(hr, f"/hr/employees/{emp['employee_id']}/edit", edit))
        assert one("SELECT designation FROM Employee WHERE employee_id=%s", (emp["employee_id"],))["designation"] == "Senior QA Engineer"
        # deactivate: login disabled, history kept
        r = post(hr, f"/hr/employees/{emp['employee_id']}/status",
                 {"action": "deactivate", "status": "Resigned", "date_of_exit": date.today().isoformat()})
        assert "deactivated" in text(r)
        c = app.test_client()
        post(c, "/login", {"username": "test.person990", "password": "TempPass9"})
        assert c.get("/employee/dashboard").status_code == 302
        # reactivate: works again
        assert "reactivated" in text(post(hr, f"/hr/employees/{emp['employee_id']}/status", {"action": "reactivate"}))
        assert login(app, "test.person990", "TempPass9")
    finally:
        sql("DELETE FROM Salary WHERE employee_id IN (SELECT employee_id FROM Employee WHERE employee_code='EMP990')", fetch=False)
        sql("DELETE FROM Employee WHERE employee_code='EMP990'", fetch=False)


def test_new_employee_validation_errors_are_shown_and_nothing_is_saved(app, hr):
    before = one("SELECT COUNT(*) AS n FROM Employee")["n"]
    bad = dict(NEW_EMP, employee_code="XYZ1", email="not-an-email", phone="12ab", pan_number="abc", date_of_birth="2030-01-01")
    r = post(hr, "/hr/employees/new", bad)
    page = text(r)
    assert "Please correct the highlighted fields" in page
    for fragment in ("Employee code", "E-mail", "Phone", "PAN"):
        assert fragment in page
    assert one("SELECT COUNT(*) AS n FROM Employee")["n"] == before


def test_duplicate_email_and_code_give_friendly_messages(app, hr):
    r = post(hr, "/hr/employees/new", dict(NEW_EMP, email="priya.nair@smartpay.example"))
    assert "An e-mail address already exists" in text(r)
    r = post(hr, "/hr/employees/new", dict(NEW_EMP, employee_code="EMP001"))
    assert "employee code already exists" in text(r)
    assert one("SELECT COUNT(*) AS n FROM Employee WHERE employee_code='EMP990'")["n"] == 0


def test_department_crud_and_protected_delete(app, hr):
    try:
        assert "Department created" in text(post(hr, "/hr/departments/save", {"department_name": "Test Dept 990", "location": "Pune"}))
        dept = one("SELECT department_id FROM Department WHERE department_name='Test Dept 990'")
        assert "Department updated" in text(post(hr, "/hr/departments/save", {"department_id": dept["department_id"],
                                                  "department_name": "Test Dept 990", "location": "Mumbai"}))
        assert one("SELECT location FROM Department WHERE department_id=%s", (dept["department_id"],))["location"] == "Mumbai"
        assert "department name already exists" in text(post(hr, "/hr/departments/save", {"department_name": "Engineering"}))
        assert "Department deleted" in text(post(hr, f"/hr/departments/{dept['department_id']}/delete"))
        # a department with employees cannot be deleted
        r = post(hr, "/hr/departments/1/delete")
        assert "still in use" in text(r) and one("SELECT COUNT(*) AS n FROM Department WHERE department_id=1")["n"] == 1
    finally:
        sql("DELETE FROM Department WHERE department_name='Test Dept 990'", fetch=False)


# =============================================================== 5. HR: attendance
def test_attendance_add_duplicate_edit_and_validation(app, hr):
    day = "2026-08-01"                                   # a Saturday: no sample row exists
    try:
        ok = post(hr, "/hr/attendance/save", {"employee_id": 12, "attendance_date": day, "status": "Present",
                                              "check_in_time": "09:00", "check_out_time": "18:00"})
        assert "Attendance record added" in text(ok)
        dup = post(hr, "/hr/attendance/save", {"employee_id": 12, "attendance_date": day, "status": "Present", "check_in_time": "09:10"})
        assert "Duplicate attendance" in text(dup)
        row = one("SELECT attendance_id FROM Attendance WHERE employee_id=12 AND attendance_date=%s", (day,))
        upd = post(hr, "/hr/attendance/save", {"attendance_id": row["attendance_id"], "employee_id": 12, "attendance_date": day,
                                               "status": "Half Day", "check_in_time": "09:00", "check_out_time": "13:00"})
        assert "updated" in text(upd)
        assert one("SELECT status FROM Attendance WHERE attendance_id=%s", (row["attendance_id"],))["status"] == "Half Day"
        bad = post(hr, "/hr/attendance/save", {"attendance_id": row["attendance_id"], "employee_id": 12, "attendance_date": day,
                                               "status": "Present", "check_in_time": "10:00", "check_out_time": "09:00"})
        assert "later than check-in" in text(bad)
        assert "Check-out" in text(post(hr, "/hr/attendance/save", {"employee_id": 12, "attendance_date": "2026-08-08",
                                                                   "status": "Present", "check_in_time": "09:00", "check_out_time": "9am"}))
    finally:
        sql("DELETE FROM Attendance WHERE employee_id=12 AND attendance_date IN ('2026-08-01', '2026-08-08')", fetch=False)


def test_attendance_for_future_date_is_rejected(app, hr):
    future = (date.today() + timedelta(days=10)).isoformat()
    r = post(hr, "/hr/attendance/save", {"employee_id": 12, "attendance_date": future, "status": "Present", "check_in_time": "09:00"})
    assert "future date" in text(r)
    assert one("SELECT COUNT(*) AS n FROM Attendance WHERE attendance_date=%s", (future,))["n"] == 0


def test_attendance_page_filters(app, hr):
    page = text(hr.get("/hr/attendance?date_from=2026-09-14&date_to=2026-09-14"))
    assert "Holiday" in page and "Company holiday" in page
    assert "Late" in text(hr.get("/hr/attendance?date_from=2026-10-01&date_to=2026-10-31&employee=10&status=Present"))
    assert hr.get("/hr/attendance?date_from=garbage").status_code == 200


# =============================================================== 6. leave workflow
def _cleanup_leaves(*ids):
    for lid in ids:
        sql("DELETE FROM Attendance WHERE leave_id=%s", (lid,), fetch=False)
        sql("DELETE FROM Leave_Request WHERE leave_id=%s", (lid,), fetch=False)


def test_leave_apply_overlap_approve_and_attendance_rows(app, rohan, hr):
    ids = []
    try:
        r = post(rohan, "/employee/leaves", {"leave_type": "Casual", "start_date": "2026-12-14", "end_date": "2026-12-15", "reason": "Family event"})
        assert "Leave request submitted" in text(r) and "Family event" in text(r)
        leave = one("SELECT leave_id, status FROM Leave_Request WHERE employee_id=5 AND start_date='2026-12-14'")
        ids.append(leave["leave_id"])
        assert leave["status"] == "Pending"
        overlap = post(rohan, "/employee/leaves", {"leave_type": "Sick", "start_date": "2026-12-15", "end_date": "2026-12-16", "reason": "Clash"})
        assert "overlap" in text(overlap)
        appr = post(hr, f"/hr/leaves/{leave['leave_id']}/review", {"decision": "Approved", "remarks": "Enjoy"})
        assert "approved" in text(appr)
        row = one("SELECT status, reviewed_by FROM Leave_Request WHERE leave_id=%s", (leave["leave_id"],))
        assert row["status"] == "Approved" and row["reviewed_by"] == 1
        days = sql("SELECT attendance_date, status FROM Attendance WHERE leave_id=%s ORDER BY attendance_date", (leave["leave_id"],))
        assert [str(d["attendance_date"]) for d in days] == ["2026-12-14", "2026-12-15"] and all(d["status"] == "On Leave" for d in days)
        again = post(hr, f"/hr/leaves/{leave['leave_id']}/review", {"decision": "Rejected"})
        assert "Only pending leave requests can be reviewed" in text(again)
    finally:
        _cleanup_leaves(*ids)


def test_leave_rejection_creates_no_attendance(app, rohan, hr):
    ids = []
    try:
        post(rohan, "/employee/leaves", {"leave_type": "Casual", "start_date": "2026-12-17", "end_date": "2026-12-17", "reason": "Errand"})
        leave = one("SELECT leave_id FROM Leave_Request WHERE employee_id=5 AND start_date='2026-12-17'")
        ids.append(leave["leave_id"])
        assert "rejected" in text(post(hr, f"/hr/leaves/{leave['leave_id']}/review", {"decision": "Rejected", "remarks": "Deadline"}))
        assert one("SELECT status FROM Leave_Request WHERE leave_id=%s", (leave["leave_id"],))["status"] == "Rejected"
        assert one("SELECT COUNT(*) AS n FROM Attendance WHERE leave_id=%s", (leave["leave_id"],))["n"] == 0
        assert "Deadline" in text(rohan.get("/employee/leaves"))
    finally:
        _cleanup_leaves(*ids)


def test_hr_cannot_review_own_leave(app, hr2):
    r = post(hr2, "/hr/leaves/13/review", {"decision": "Approved"})              # leave 13 is Rahul's own request
    assert "cannot review their own leave request" in text(r)
    assert one("SELECT status FROM Leave_Request WHERE leave_id=13")["status"] == "Pending"
    assert "Your own request" in text(hr2.get("/hr/leaves?status=Pending"))


def test_employee_can_cancel_own_pending_leave(app, rohan):
    ids = []
    try:
        post(rohan, "/employee/leaves", {"leave_type": "Casual", "start_date": "2026-12-18", "end_date": "2026-12-18", "reason": "Maybe"})
        leave = one("SELECT leave_id FROM Leave_Request WHERE employee_id=5 AND start_date='2026-12-18'")
        ids.append(leave["leave_id"])
        assert "cancelled" in text(post(rohan, f"/employee/leaves/{leave['leave_id']}/cancel"))
        assert one("SELECT status FROM Leave_Request WHERE leave_id=%s", (leave["leave_id"],))["status"] == "Cancelled"
    finally:
        _cleanup_leaves(*ids)


def test_leave_form_validation(app, rohan):
    before = one("SELECT COUNT(*) AS n FROM Leave_Request")["n"]
    assert "cannot be before the start date" in text(post(rohan, "/employee/leaves", {"leave_type": "Casual", "start_date": "2026-12-20", "end_date": "2026-12-19", "reason": "x"}))
    assert "cannot be before" in text(post(rohan, "/employee/leaves", {"leave_type": "Casual", "start_date": "2026-01-05", "end_date": "2026-01-06", "reason": "old"}))
    assert "Reason" in text(post(rohan, "/employee/leaves", {"leave_type": "Casual", "start_date": "2026-12-21", "end_date": "2026-12-21", "reason": ""}))
    assert "Leave type" in text(post(rohan, "/employee/leaves", {"leave_type": "Holiday", "start_date": "2026-12-21", "end_date": "2026-12-21", "reason": "x"}))
    assert one("SELECT COUNT(*) AS n FROM Leave_Request")["n"] == before


# =============================================================== 7. salary structures
def test_salary_revision_keeps_history_and_validates(app, hr, fixture_employee):
    emp = fixture_employee("EMP991", with_salary=False)
    url = f"/hr/salaries/{emp}/revise"
    first = {"basic_salary": "30000", "hra": "12000", "special_allowance": "5000", "other_allowance": "1000", "pf_percent": "12",
             "effective_from": "2026-06-01", "revision_reason": "Joining salary"}
    assert "Salary structure revised" in text(post(hr, url, first))
    second = dict(first, basic_salary="34000", effective_from="2026-09-01", revision_reason="Appraisal")
    assert "Salary structure revised" in text(post(hr, url, second))
    rows = sql("SELECT basic_salary, effective_from, effective_to FROM Salary WHERE employee_id=%s ORDER BY effective_from", (emp,))
    assert len(rows) == 2 and str(rows[0]["effective_to"]) == "2026-08-31" and rows[1]["effective_to"] is None
    assert "34,000.00" in text(hr.get(f"/hr/salaries/{emp}")) and "30,000.00" in text(hr.get(f"/hr/salaries/{emp}"))
    assert "Basic salary" in text(post(hr, url, dict(first, basic_salary="-5", effective_from="2026-12-01")))
    assert "Basic salary" in text(post(hr, url, dict(first, basic_salary="0", effective_from="2026-12-01")))
    assert "must be after the current salary start date" in text(post(hr, url, dict(first, effective_from="2026-09-01")))
    assert one("SELECT COUNT(*) AS n FROM Salary WHERE employee_id=%s", (emp,))["n"] == 2


def test_salary_revision_into_a_paid_month_is_rejected(app, hr):
    before = one("SELECT COUNT(*) AS n FROM Salary WHERE employee_id=5")["n"]
    r = post(hr, "/hr/salaries/5/revise", {"basic_salary": "60000", "hra": "22000", "special_allowance": "14000", "other_allowance": "3000",
                                           "pf_percent": "12", "effective_from": "2026-10-15", "revision_reason": "Backdated"})
    assert "payroll is already generated" in text(r)
    assert one("SELECT COUNT(*) AS n FROM Salary WHERE employee_id=5")["n"] == before


def test_salary_pages(app, hr):
    page = text(hr.get("/hr/salaries"))
    assert "Salary structures" in page and "Amit Patel" in page and "No salary structure" not in page


# =============================================================== 8. payroll
def test_generate_payroll_is_idempotent_and_blocks_unfinished_month(app, hr, baseline):
    before = one("SELECT COUNT(*) AS n FROM Payroll")["n"]
    r = post(hr, "/hr/payroll/generate", {"month": 10, "year": 2026})
    assert "0 payslip(s) created, 12 already existed" in text(r)
    r = post(hr, "/hr/payroll/generate", {"month": date.today().month, "year": date.today().year})
    assert "only after the month has ended" in text(r)
    assert "Month" in text(post(hr, "/hr/payroll/generate", {"month": 13, "year": 2026}))
    assert one("SELECT COUNT(*) AS n FROM Payroll")["n"] == before


def test_generate_payroll_for_new_employee_then_mark_paid(app, hr, fixture_employee):
    emp = fixture_employee("EMP992")
    for day in range(5, 10):                         # one working week recorded; the other days count as loss of pay
        sql("""INSERT INTO Attendance (employee_id, attendance_date, check_in_time, check_out_time, status, recorded_by)
               VALUES (%s, %s, '09:00:00', '18:00:00', 'Present', 1)""", (emp, f"2026-10-{day:02d}"), fetch=False)
    r = post(hr, "/hr/payroll/generate", {"month": 10, "year": 2026})
    assert "1 payslip(s) created, 12 already existed" in text(r)
    row = one("SELECT payroll_id, payment_status, net_salary, gross_salary FROM Payroll WHERE employee_id=%s AND pay_month=10", (emp,))
    assert row["payment_status"] == "Generated" and 0 < row["net_salary"] < row["gross_salary"]
    pay = one("SELECT days_present, lop_days, total_working_days FROM Payroll WHERE payroll_id=%s", (row["payroll_id"],))
    assert float(pay["days_present"]) == 5 and float(pay["lop_days"]) == pay["total_working_days"] - 5
    register = text(hr.get("/hr/payroll?month=10&year=2026"))
    assert "Fixture" in register and "Payroll register" in register
    assert "Select at least one" in text(post(hr, "/hr/payroll/mark-paid", {"month": 10, "year": 2026, "payment_date": date.today().isoformat(), "payment_mode": "Cash"}))
    future = (date.today() + timedelta(days=5)).isoformat()
    assert "Payment date" in text(post(hr, "/hr/payroll/mark-paid", {"month": 10, "year": 2026, "payroll_id": row["payroll_id"], "payment_date": future, "payment_mode": "Cash"}))
    ok = post(hr, "/hr/payroll/mark-paid", {"month": 10, "year": 2026, "payroll_id": row["payroll_id"],
                                            "payment_date": date.today().isoformat(), "payment_mode": "Bank Transfer"})
    assert "1 payslip(s) marked as paid" in text(ok)
    assert one("SELECT payment_status FROM Payroll WHERE payroll_id=%s", (row["payroll_id"],))["payment_status"] == "Paid"
    assert one("SELECT COUNT(*) AS n FROM Payroll WHERE pay_month=10 AND pay_year=2026 AND payment_status='Paid'")["n"] == 1
    again = post(hr, "/hr/payroll/mark-paid", {"month": 10, "year": 2026, "payroll_id": row["payroll_id"],
                                               "payment_date": date.today().isoformat(), "payment_mode": "Cash"})
    assert "0 payslip(s) marked" in text(again)
    slip = text(hr.get(f"/hr/payroll/{row['payroll_id']}/slip"))
    assert "Salary slip" in slip and "Paid" in slip


def test_payroll_register_totals_and_slip_numbers(app, hr):
    page = text(hr.get("/hr/payroll?month=9&year=2026"))
    assert "947,981.87" in page and "1,091,054.75" in page          # same totals as the Phase 3 report
    slip_id = one("SELECT payroll_id FROM Payroll WHERE employee_id=4 AND pay_month=9 AND pay_year=2026")["payroll_id"]
    slip = text(hr.get(f"/hr/payroll/{slip_id}/slip"))
    assert "103,261.71" in slip and "Priya Nair" in slip and "20,142.86" in slip
    assert hr.get("/hr/payroll/999999/slip").status_code == 404


def test_employee_sees_own_payment_history_and_slip(app, priya):
    page = text(priya.get("/employee/slips"))
    assert "103,261.71" in page and "Paid" in page and "Generated" in page
    slip = text(priya.get("/employee/slips/2026/9"))
    assert "103,261.71" in slip and "120,857.14" in slip


# =============================================================== 9. reports
def test_all_reports_render_with_expected_row_counts(app, hr):
    expected = {"monthly-attendance": 12, "late-marks": 12, "department-expenditure": 4, "payroll-summary": 3,
                "leave-utilization": 11, "attendance-percentage": 12, "excessive-absences": 7}
    for slug, rows in expected.items():
        r = hr.get(f"/hr/reports/{slug}")
        assert r.status_code == 200
        assert re.search(rf"{rows} row\(s\)", text(r)), f"{slug}: expected {rows} rows"


def test_report_values_match_phase_3(app, hr):
    page = text(hr.get("/hr/reports/department-expenditure?year=2026&month=9"))
    assert "947,981.87" in page and "TOTAL" in page and "543,275.45" in page
    page = text(hr.get("/hr/reports/monthly-attendance?year=2026&month=9"))
    assert "81.25" in page and "78.57" in page


def test_report_formats_and_titles_are_rendered_correctly(app, hr):
    """Regression test: literal % signs in SQL once leaked into dates and column titles."""
    pay = text(hr.get("/hr/reports/payroll-summary?year=2026"))
    assert "Sep 2026" in pay and "Change %" in pay and "%b" not in pay and "%%" not in pay
    late = text(hr.get("/hr/reports/late-marks?date_from=2026-08-01&date_to=2026-10-31"))
    assert re.search(r"\b09:4\d\b", late) and "Late % of days" in late and "%H" not in late
    abs_ = text(hr.get("/hr/reports/excessive-absences?date_from=2026-08-01&date_to=2026-10-31&threshold=3"))
    assert "Aug 2026" in abs_ and "%b" not in abs_
    three = text(hr.get("/hr/reports/attendance-percentage?year=2026&month=10"))
    assert "Aug 2026 %" in three and "Sep 2026 %" in three and "Oct 2026 %" in three
    for slug in ("monthly-attendance", "department-expenditure", "leave-utilization"):
        page = text(hr.get(f"/hr/reports/{slug}?year=2026&month=9"))
        assert "%%" not in page and "pct" not in page
    csv = hr.get("/hr/reports/department-expenditure?year=2026&month=9&format=csv").get_data(as_text=True)
    assert "Share of net %" in csv and "%%" not in csv


def test_report_csv_export(app, hr):
    r = hr.get("/hr/reports/department-expenditure?year=2026&month=9&format=csv")
    assert r.status_code == 200 and r.headers["Content-Type"].startswith("text/csv")
    lines = r.get_data(as_text=True).strip().splitlines()
    assert lines[0].startswith("Department,Employees paid") and len(lines) == 5
    assert "attachment" in r.headers["Content-Disposition"]


def test_report_parameters_are_validated_not_trusted(app, hr):
    assert "out of range" in text(hr.get("/hr/reports/monthly-attendance?month=13&year=2026"))
    assert "must be numbers" in text(hr.get("/hr/reports/monthly-attendance?month=abc&year=2026"))
    assert hr.get("/hr/reports/payroll-summary?year=2026;DROP TABLE Employee").status_code == 200
    assert hr.get("/hr/reports/late-marks?date_from=2026-10-31&date_to=2026-08-01").status_code == 200
    assert hr.get("/hr/reports/no-such-report").status_code == 404
    assert one("SELECT COUNT(*) AS n FROM Employee")["n"] >= 12


# =============================================================== 10. pages, headers, errors
def test_security_headers_and_error_pages(app, hr):
    r = hr.get("/hr/dashboard")
    assert r.headers["X-Frame-Options"] == "DENY" and r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["Cache-Control"] == "no-store"
    nf = hr.get("/no/such/page")
    assert nf.status_code == 404 and "Traceback" not in nf.get_data(as_text=True)
    assert hr.get("/hr/payroll/generate").status_code == 405
    assert hr.get("/hr/employees/999999").status_code == 404


def test_user_input_is_escaped_in_pages(app, hr):
    r = hr.get('/hr/employees?q=<script>alert(1)</script>')
    body = r.get_data(as_text=True)
    assert "<script>alert(1)</script>" not in body and "&lt;script&gt;" in body


def test_employee_dashboard_and_profile(app, priya):
    dash = text(priya.get("/employee/dashboard"))
    assert "Hello, Priya" in dash and "Senior Software Engineer" in dash and "payChart" in dash
    prof = text(priya.get("/employee/profile"))
    assert "priya.nair@smartpay.example" in prof and "XXXXXX8901" in prof and "31245678901" not in prof


# =============================================================== 11. final check
def test_zz_database_is_unchanged_after_all_tests(baseline):
    before, query = baseline
    assert one(query) == before
