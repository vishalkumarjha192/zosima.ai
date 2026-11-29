"""SmartPay - Payroll & Attendance Management System (Flask application factory)."""
import logging
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFError, CSRFProtect

from config import Config

csrf = CSRFProtect()


def create_app(overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if overrides:
        app.config.update(overrides)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    csrf.init_app(app)

    from routes import auth, employee, hr
    app.register_blueprint(auth.bp)
    app.register_blueprint(hr.bp)
    app.register_blueprint(employee.bp)

    # ---- template helpers
    @app.template_filter("money")
    def money(v):
        return "-" if v is None else f"{Decimal(v):,.2f}"

    @app.template_filter("dt")
    def fmt_date(v):
        if isinstance(v, datetime):
            return f"{v:%d %b %Y, %H:%M}"
        return f"{v:%d %b %Y}" if isinstance(v, date) else ("-" if v in (None, "") else str(v))

    @app.template_filter("hhmm")
    def fmt_time(v):
        if v is None:
            return "-"
        if isinstance(v, timedelta):
            secs = int(v.total_seconds())
            return f"{secs // 3600:02d}:{secs % 3600 // 60:02d}"
        if isinstance(v, time):
            return f"{v:%H:%M}"
        return str(v)

    @app.template_filter("num")
    def num(v):
        """Whole numbers without decimals, others with two (report cells)."""
        d = Decimal(v)
        return f"{int(d):,}" if d == d.to_integral_value() else f"{d:,.2f}"

    @app.template_filter("monthname")
    def monthname(m):
        return date(2000, int(m), 1).strftime("%B")

    @app.context_processor
    def inject_user():
        return {"current_role": session.get("role"), "current_name": session.get("name")}

    # ---- security headers and cache control
    @app.after_request
    def headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        if session.get("user_id"):
            resp.headers["Cache-Control"] = "no-store"      # signed-in pages are not cached
        return resp

    # ---- error pages (never show stack traces or SQL)
    def _error(code, title, text):
        return render_template("error.html", code=code, title=title, text=text), code

    @app.errorhandler(403)
    def forbidden(_):
        return _error(403, "Access denied", "You do not have permission to open this page.")

    @app.errorhandler(404)
    def not_found(_):
        return _error(404, "Page not found", "The page or record you asked for does not exist.")

    @app.errorhandler(405)
    def not_allowed(_):
        return _error(405, "Method not allowed", "That action is not available here.")

    @app.errorhandler(400)
    def bad_request(_):
        return _error(400, "Bad request", "The request could not be understood.")

    @app.errorhandler(CSRFError)
    def csrf_error(_):
        flash("Your session form expired or was invalid. Please try again.", "warning")
        return redirect(request.referrer if request.referrer and request.referrer.startswith(request.host_url)
                        else url_for("auth.login")), 303

    @app.errorhandler(500)
    def server_error(_):
        return _error(500, "Something went wrong", "An unexpected error occurred. It has been logged.")

    return app


app = create_app()

if __name__ == "__main__":
    import os
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "5000")),
            debug=os.environ.get("FLASK_DEBUG", "0") == "1")
