"""Authentication: login, logout, password change, role-based redirection."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import db
from utils.decorators import login_required
from utils.errors import friendly_error
from utils.validators import password_problem

bp = Blueprint("auth", __name__)

# Hash of a throw-away password: checked when the username is unknown so that
# "unknown user" and "wrong password" take about the same time.
_DUMMY_HASH = generate_password_hash("not-a-real-password-1")
GENERIC_FAIL = "Invalid username or password."


def dashboard_for(role):
    return url_for("hr.dashboard") if role == "HR_ADMIN" else url_for("employee.dashboard")


@bp.route("/")
def index():
    if session.get("user_id"):
        return redirect(dashboard_for(session.get("role")))
    return redirect(url_for("auth.login"))


@bp.route("/health")
def health():
    return {"status": "ok"}


@bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(dashboard_for(session.get("role")))
    if request.method == "POST":
        username = (request.form.get("username") or "").strip().lower()[:50]
        password = request.form.get("password") or ""
        try:
            rows, _ = db.call("auth", "auth_get_login", (username,))
            user = rows[0] if rows else None
            if user is None:
                check_password_hash(_DUMMY_HASH, password)
                flash(GENERIC_FAIL, "danger")
            elif user["is_locked"]:
                if check_password_hash(user["password_hash"], password):
                    flash("This account is locked after repeated failed sign-ins. Please contact HR.", "danger")
                else:
                    flash(GENERIC_FAIL, "danger")
            elif not user["is_active"]:
                check_password_hash(_DUMMY_HASH, password)
                flash(GENERIC_FAIL, "danger")
            elif not check_password_hash(user["password_hash"], password):
                db.call("auth", "auth_record_login", (user["user_id"], 0))
                flash(GENERIC_FAIL, "danger")
            else:
                db.call("auth", "auth_record_login", (user["user_id"], 1))
                prof, _ = db.call("emp", "emp_get_profile", (user["user_id"],))
                name = f"{prof[0]['first_name']} {prof[0]['last_name']}" if prof else user["username"]
                session.clear()                         # new session: prevents session fixation
                session.permanent = True
                session.update(user_id=user["user_id"], employee_id=user["employee_id"],
                               username=user["username"], role=user["role"], name=name)
                flash(f"Welcome back, {name}.", "success")
                return redirect(dashboard_for(user["role"]))
        except db.Error as err:
            msg, cat = friendly_error(err)
            flash(msg, cat)
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))


@bp.route("/account/password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        old = request.form.get("old_password") or ""
        new = request.form.get("new_password") or ""
        confirm = request.form.get("confirm_password") or ""
        problem = password_problem(new)
        if new != confirm:
            problem = "The new passwords do not match."
        if problem:
            flash(problem, "danger")
            return render_template("password.html")
        try:
            rows, _ = db.call("auth", "auth_get_login", (session["username"],))
            if not rows or not check_password_hash(rows[0]["password_hash"], old):
                flash("Your current password is not correct.", "danger")
                return render_template("password.html")
            new_hash = generate_password_hash(new)
            if session["role"] == "HR_ADMIN":
                db.execute("hr", "UPDATE User_Login SET password_hash = %s, failed_attempts = 0 WHERE user_id = %s",
                           (new_hash, session["user_id"]))
            else:
                db.call("emp", "emp_change_password", (session["user_id"], new_hash))
            flash("Password changed.", "success")
            return redirect(url_for("auth.index"))
        except db.Error as err:
            msg, cat = friendly_error(err)
            flash(msg, cat)
    return render_template("password.html")
