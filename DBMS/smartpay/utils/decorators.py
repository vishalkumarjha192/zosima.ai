"""Role-based access control. Every protected route is wrapped by exactly one of these."""
from functools import wraps

from flask import abort, flash, redirect, session, url_for


def _signed_in():
    return bool(session.get("user_id"))


def login_required(view):
    """Any signed-in user."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not _signed_in():
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    wrapper.rbac = "login"
    return wrapper


def hr_required(view):
    """HR/Admin only: other roles get 403, anonymous users go to the login page."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not _signed_in():
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("auth.login"))
        if session.get("role") != "HR_ADMIN":
            abort(403)
        return view(*args, **kwargs)
    wrapper.rbac = "hr"
    return wrapper
