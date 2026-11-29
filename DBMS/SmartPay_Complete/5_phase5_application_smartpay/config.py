"""SmartPay configuration. Values come from environment variables (see .env.example)."""
import os
import secrets
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


def _env(name, default=None):
    return os.environ.get(name, default)


class Config:
    # Sessions / cookies
    SECRET_KEY = _env("SECRET_KEY") or secrets.token_hex(32)   # set SECRET_KEY in .env for stable sessions
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env("SESSION_COOKIE_SECURE", "0") == "1"   # set to 1 behind HTTPS
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=int(_env("SESSION_MINUTES", "30")))
    WTF_CSRF_TIME_LIMIT = None            # CSRF token lives as long as the session
    MAX_CONTENT_LENGTH = 1 * 1024 * 1024  # no uploads in this app

    # Database: ONE database, THREE least-privilege accounts (Phase 4)
    DB_NAME = _env("DB_NAME", "smartpay")
    DB_HOST = _env("DB_HOST", "127.0.0.1")
    DB_PORT = int(_env("DB_PORT", "3306"))
    DB_SOCKET = _env("DB_SOCKET") or None   # optional unix socket instead of host/port
    DB_ACCOUNTS = {
        "auth": (_env("DB_AUTH_USER", "smartpay_auth"), _env("DB_AUTH_PASSWORD", "")),
        "hr":   (_env("DB_HR_USER", "smartpay_hr"),     _env("DB_HR_PASSWORD", "")),
        "emp":  (_env("DB_EMP_USER", "smartpay_emp"),   _env("DB_EMP_PASSWORD", "")),
    }
    DB_POOL_SIZE = int(_env("DB_POOL_SIZE", "5"))
