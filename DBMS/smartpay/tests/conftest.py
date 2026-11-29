"""Test fixtures. The tests run against the REAL smartpay database (a development copy!).

They need DBA credentials only to create and remove their own fixture rows:
    TEST_DB_ROOT_USER / TEST_DB_ROOT_PASSWORD  (default: root with no password)
Every test removes what it creates; the last test checks that the row counts are unchanged.
"""
import os
import re
import sys
from contextlib import contextmanager

import mysql.connector
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app                      # noqa: E402
from config import Config                       # noqa: E402

HR_PASSWORD = "Admin@123"
EMP_PASSWORD = "Employee@123"


@pytest.fixture(scope="session")
def app():
    return create_app({"TESTING": True})


@contextmanager
def root_db():
    cfg = dict(user=os.environ.get("TEST_DB_ROOT_USER", "root"), password=os.environ.get("TEST_DB_ROOT_PASSWORD", ""),
               database=Config.DB_NAME, autocommit=True)
    if Config.DB_SOCKET:
        cfg["unix_socket"] = Config.DB_SOCKET
    else:
        cfg.update(host=Config.DB_HOST, port=Config.DB_PORT)
    conn = mysql.connector.connect(**cfg)
    try:
        yield conn.cursor(dictionary=True)
    finally:
        conn.close()


def sql(query, params=None, fetch=True):
    with root_db() as cur:
        cur.execute(query, params or ())
        return cur.fetchall() if fetch else cur.rowcount


def one(query, params=None):
    rows = sql(query, params)
    return rows[0] if rows else None


def csrf_token(client):
    html = client.get("/account/password" if _signed_in(client) else "/login").get_data(as_text=True)
    return re.search(r'name="csrf-token" content="([^"]+)"', html).group(1)


def _signed_in(client):
    with client.session_transaction() as s:
        return bool(s.get("user_id"))


def post(client, url, data=None, follow=True, token=True):
    data = dict(data or {})
    if token:
        data["csrf_token"] = csrf_token(client)
    return client.post(url, data=data, follow_redirects=follow)


def login(app, username, password):
    client = app.test_client()
    resp = client.post("/login", data={"username": username, "password": password, "csrf_token": csrf_token(client)})
    assert resp.status_code == 302, f"login failed for {username}"
    return client


@pytest.fixture()
def hr(app):
    return login(app, "neha.sharma", HR_PASSWORD)


@pytest.fixture()
def hr2(app):
    return login(app, "rahul.verma", HR_PASSWORD)


@pytest.fixture()
def priya(app):          # employee 4
    return login(app, "priya.nair", EMP_PASSWORD)


@pytest.fixture()
def rohan(app):          # employee 5
    return login(app, "rohan.mehta", EMP_PASSWORD)


@pytest.fixture(scope="session")
def baseline():
    q = """SELECT (SELECT COUNT(*) FROM Employee) AS employees, (SELECT COUNT(*) FROM Department) AS departments,
                  (SELECT COUNT(*) FROM Salary) AS salaries, (SELECT COUNT(*) FROM Attendance) AS attendance,
                  (SELECT COUNT(*) FROM Leave_Request) AS leaves, (SELECT COUNT(*) FROM Payroll) AS payroll,
                  (SELECT COUNT(*) FROM User_Login) AS logins,
                  (SELECT COUNT(*) FROM Payroll WHERE payment_status = 'Paid') AS paid,
                  (SELECT COUNT(*) FROM Leave_Request WHERE status = 'Pending') AS pending"""
    return one(q), q


@pytest.fixture()
def fixture_employee():
    """A throw-away employee with a salary structure (joined 2026-06-01), removed afterwards."""
    made = []

    def make(code, with_salary=True):
        sql("""INSERT INTO Employee (employee_code, first_name, last_name, email, phone, gender, date_of_birth,
                 department_id, designation, date_of_joining, bank_name, bank_account_number)
               VALUES (%s, 'Fixture', %s, %s, %s, 'Other', '1999-01-01', 1, 'Tester', '2026-06-01', 'SBI', %s)""",
            (code, code, f"{code.lower()}@smartpay.example", "9810000" + code[3:].zfill(3), "3124567" + code[3:].zfill(4)), fetch=False)
        emp_id = one("SELECT employee_id FROM Employee WHERE employee_code = %s", (code,))["employee_id"]
        if with_salary:
            sql("""INSERT INTO Salary (employee_id, basic_salary, hra, special_allowance, other_allowance, effective_from,
                     revision_reason, created_by) VALUES (%s, 45000, 18000, 9000, 2000, '2026-06-01', 'Joining salary', 1)""",
                (emp_id,), fetch=False)
        made.append(emp_id)
        return emp_id

    yield make
    for emp_id in made:
        sql("DELETE FROM Payroll WHERE employee_id = %s", (emp_id,), fetch=False)
        sql("DELETE FROM Attendance WHERE employee_id = %s", (emp_id,), fetch=False)
        sql("DELETE FROM Leave_Request WHERE employee_id = %s", (emp_id,), fetch=False)
        sql("DELETE FROM Salary WHERE employee_id = %s", (emp_id,), fetch=False)
        sql("DELETE FROM Employee WHERE employee_id = %s", (emp_id,), fetch=False)
