"""Employee self-service. The employee is ALWAYS taken from the signed-in session, never from the URL or the form.

All data comes from the self-service stored procedures (Phase 4), which have no employee_id parameter,
and which run under the `emp` DB account (no table privileges).
"""
from datetime import date, timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

import db
from utils import reports as rpt
from utils.decorators import login_required
from utils.errors import friendly_error
from utils.validators import Validator

bp = Blueprint("employee", __name__, url_prefix="/employee")
LEAVE_TYPES = ["Casual", "Sick", "Earned", "Maternity", "Paternity", "Unpaid"]


def _flash_db(err):
    msg, cat = friendly_error(err)
    flash(msg, cat)


def _uid():
    return session["user_id"]


@bp.route("/dashboard")
@login_required
def dashboard():
    try:
        slips, _ = db.call("emp", "emp_get_salary_slips", (_uid(),))
        leaves, _ = db.call("emp", "emp_get_leaves", (_uid(),))
        today = date.today()
        att, _ = db.call("emp", "emp_get_attendance", (_uid(), today - timedelta(days=30), today))
        profile, _ = db.call("emp", "emp_get_profile", (_uid(),))
    except db.Error as err:
        _flash_db(err)
        slips, leaves, att, profile = [], [], [], []
    summary = {"present": sum(1 for a in att if a["status"] == "Present"),
               "half": sum(1 for a in att if a["status"] == "Half Day"),
               "absent": sum(1 for a in att if a["status"] == "Absent"),
               "leave": sum(1 for a in att if a["status"] == "On Leave"),
               "late": sum(int(a["is_late"] or 0) for a in att)}
    working = summary["present"] + summary["half"] + summary["absent"]
    summary["pct"] = round(100 * (summary["present"] + 0.5 * summary["half"]) / working, 1) if working else None
    chart = {"labels": [f"{date(s['pay_year'], s['pay_month'], 1):%b %Y}" for s in slips[:6]][::-1],
             "values": [float(s["net_salary"]) for s in slips[:6]][::-1]}
    pending = [lv for lv in leaves if lv["status"] == "Pending"]
    return render_template("employee/dashboard.html", profile=profile[0] if profile else None, slips=slips,
                           last_slip=slips[0] if slips else None, summary=summary, chart=chart,
                           pending=pending, recent_leaves=leaves[:4])


@bp.route("/profile")
@login_required
def profile():
    try:
        rows, _ = db.call("emp", "emp_get_profile", (_uid(),))
    except db.Error as err:
        _flash_db(err)
        rows = []
    if not rows:
        abort(404)
    return render_template("employee/profile.html", p=rows[0])


@bp.route("/attendance")
@login_required
def attendance():
    y, m = rpt.previous_month()
    v = Validator(request.args)
    d_from = v.date("date_from", "From", required=False) or date(y, m, 1)
    d_to = v.date("date_to", "To", required=False) or date.today()
    if d_to < d_from or (d_to - d_from).days > 366:
        flash("Choose a valid date range of at most one year.", "warning")
        d_from, d_to = date(y, m, 1), date.today()
    try:
        rows, _ = db.call("emp", "emp_get_attendance", (_uid(), d_from, d_to))
    except db.Error as err:
        _flash_db(err)
        rows = []
    counts = {s: sum(1 for r in rows if r["status"] == s) for s in ("Present", "Half Day", "Absent", "On Leave", "Holiday")}
    counts["Late"] = sum(int(r["is_late"] or 0) for r in rows)
    return render_template("employee/attendance.html", rows=rows, d_from=d_from, d_to=d_to, counts=counts)


@bp.route("/leaves", methods=["GET", "POST"])
@login_required
def leaves():
    if request.method == "POST":
        v = Validator(request.form)
        v.choice("leave_type", "Leave type", LEAVE_TYPES)
        v.date("start_date", "Start date", minimum=date.today() - timedelta(days=7), maximum=date.today() + timedelta(days=366))
        v.date("end_date", "End date", maximum=date.today() + timedelta(days=366))
        v.text("reason", "Reason", 255)
        if not v.errors and v.data["end_date"] < v.data["start_date"]:
            v.errors["end_date"] = "End date: cannot be before the start date"
        if v.errors:
            flash(next(iter(v.errors.values())), "danger")
        else:
            d = v.data
            try:
                db.call("emp", "emp_apply_leave", (_uid(), d["leave_type"], d["start_date"], d["end_date"], d["reason"]),
                        out_vars=("leave_id",))
                flash("Leave request submitted. HR will review it.", "success")
                return redirect(url_for("employee.leaves"))
            except db.Error as err:
                _flash_db(err)
    try:
        rows, _ = db.call("emp", "emp_get_leaves", (_uid(),))
    except db.Error as err:
        _flash_db(err)
        rows = []
    return render_template("employee/leaves.html", rows=rows, types=LEAVE_TYPES, today=date.today(),
                           form=request.form if request.method == "POST" else {})


@bp.route("/leaves/<int:leave_id>/cancel", methods=["POST"])
@login_required
def leave_cancel(leave_id):
    try:
        db.call("emp", "emp_cancel_leave", (_uid(), leave_id))
        flash("Leave request cancelled.", "success")
    except db.Error as err:
        _flash_db(err)
    return redirect(url_for("employee.leaves"))


@bp.route("/slips")
@login_required
def slips():
    try:
        rows, _ = db.call("emp", "emp_get_salary_slips", (_uid(),))
    except db.Error as err:
        _flash_db(err)
        rows = []
    return render_template("employee/slips.html", rows=rows)


@bp.route("/slips/<int:year>/<int:month>")
@login_required
def slip(year, month):
    if not (2000 <= year <= 2100 and 1 <= month <= 12):
        abort(404)
    try:
        rows, _ = db.call("emp", "emp_get_salary_slip", (_uid(), month, year))
    except db.Error as err:
        _flash_db(err)
        return redirect(url_for("employee.slips"))
    if not rows:
        abort(404)
    return render_template("shared/slip.html", slip=rows[0], back=url_for("employee.slips"))
