"""Turn database errors into safe, friendly messages. Raw SQL errors are never shown to users."""
import re

from flask import current_app

UNIQUE_NAMES = {
    "uq_employee_code": "employee code", "uq_employee_email": "e-mail address",
    "uq_employee_phone": "phone number", "uq_employee_pan": "PAN number",
    "uq_login_username": "username", "uq_login_employee": "login for this employee",
    "uq_department_name": "department name", "uq_department_head": "department head",
    "uq_att_emp_date": "attendance record for this date",
    "uq_payroll_emp_period": "payroll record for this month",
    "uq_salary_emp_from": "salary revision with this effective date",
    "uq_salary_one_current": "open-ended salary row",
}
CHECK_NAMES = {
    "chk_emp_pan": "PAN must look like ABCDE1234F (capital letters).",
    "chk_emp_phone": "Phone must be 10 to 15 digits.",
    "chk_emp_email": "E-mail address is not valid.",
    "chk_emp_code": "Employee code must look like EMP001.",
    "chk_emp_dob": "Date of birth must be before the joining date.",
    "chk_emp_exit": "Exit date cannot be before the joining date.",
    "chk_emp_status": "An inactive employee needs an exit date; an active employee must not have one.",
    "chk_pay_paid": "A paid payslip needs a payment date.",
    "chk_login_hash": "Password was not stored as a secure hash.",
}


def friendly_error(err):
    """Return (message, category) for a mysql.connector error."""
    errno = getattr(err, "errno", None)
    msg = getattr(err, "msg", str(err)) or ""
    if errno == 1644:                      # SIGNAL raised by our own triggers/procedures: written by us, safe to show
        return msg, "danger"
    if errno == 1062:
        m = re.search(r"for key '(?:[^.']+\.)?([^']+)'", msg)
        what = UNIQUE_NAMES.get(m.group(1), "record") if m else "record"
        article = "An" if what[:1] in "aeiou" else "A"
        return f"{article} {what} already exists.", "danger"
    if errno == 3819:
        m = re.search(r"'(chk_[a-z_]+)'", msg)
        return CHECK_NAMES.get(m.group(1), "A value is not allowed by a database rule.") if m else "A value is not allowed by a database rule.", "danger"
    if errno == 1451:
        return "This record is still in use by other records and cannot be removed.", "danger"
    if errno == 1452:
        return "A selected related record does not exist.", "danger"
    if errno in (1142, 1143, 1370, 1044, 1045):
        current_app.logger.warning("Permission error from database: %s", msg)
        return "You do not have permission to do that.", "danger"
    if errno in (1264, 1366, 1292, 1265, 1406):
        return "One of the values is out of range or in the wrong format.", "danger"
    current_app.logger.exception("Unexpected database error: %s", msg)
    return "Something went wrong while talking to the database. Please try again.", "danger"
