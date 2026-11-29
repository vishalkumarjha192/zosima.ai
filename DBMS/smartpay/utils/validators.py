"""Small server-side validation helper (client-side checks are only a convenience)."""
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9]{10,15}$")
PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
CODE_RE = re.compile(r"^EMP[0-9]{3,6}$")
USERNAME_RE = re.compile(r"^[a-z0-9._-]{4,50}$")


def like_pattern(text):
    """Escape LIKE wildcards in user text, then wrap it for a contains-search."""
    text = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{text}%"


def password_problem(pw):
    if len(pw) < 8:
        return "Password must be at least 8 characters."
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"[0-9]", pw):
        return "Password must contain letters and digits."
    return None


class Validator:
    def __init__(self, source):
        self.src = source
        self.data = {}
        self.errors = {}

    def _raw(self, key):
        return (self.src.get(key) or "").strip()

    def _fail(self, key, label, text):
        self.errors[key] = f"{label}: {text}"
        self.data[key] = None

    def text(self, key, label, max_len=100, required=True, regex=None, regex_msg=None, upper=False, lower=False):
        v = self._raw(key)
        if upper:
            v = v.upper()
        if lower:
            v = v.lower()
        if not v:
            if required:
                return self._fail(key, label, "is required")
            self.data[key] = None
            return None
        if len(v) > max_len:
            return self._fail(key, label, f"must be at most {max_len} characters")
        if regex and not regex.match(v):
            return self._fail(key, label, regex_msg or "has an invalid format")
        self.data[key] = v
        return v

    def choice(self, key, label, options, required=True):
        v = self._raw(key)
        if not v and not required:
            self.data[key] = None
            return None
        if v not in options:
            return self._fail(key, label, "has an invalid value")
        self.data[key] = v
        return v

    def integer(self, key, label, required=True, minimum=1):
        v = self._raw(key)
        if not v:
            if required:
                return self._fail(key, label, "is required")
            self.data[key] = None
            return None
        try:
            n = int(v)
        except ValueError:
            return self._fail(key, label, "must be a whole number")
        if n < minimum:
            return self._fail(key, label, f"must be at least {minimum}")
        self.data[key] = n
        return n

    def date(self, key, label, required=True, minimum=None, maximum=None):
        v = self._raw(key)
        if not v:
            if required:
                return self._fail(key, label, "is required")
            self.data[key] = None
            return None
        try:
            d = datetime.strptime(v, "%Y-%m-%d").date()
        except ValueError:
            return self._fail(key, label, "must be a valid date")
        if minimum and d < minimum:
            return self._fail(key, label, f"cannot be before {minimum:%d %b %Y}")
        if maximum and d > maximum:
            return self._fail(key, label, f"cannot be after {maximum:%d %b %Y}")
        self.data[key] = d
        return d

    def time(self, key, label, required=False):
        v = self._raw(key)
        if not v:
            if required:
                return self._fail(key, label, "is required")
            self.data[key] = None
            return None
        for fmt in ("%H:%M", "%H:%M:%S"):
            try:
                t = datetime.strptime(v, fmt).time()
                self.data[key] = t.strftime("%H:%M:%S")
                return self.data[key]
            except ValueError:
                pass
        return self._fail(key, label, "must be a time like 09:30")

    def money(self, key, label, required=True, minimum=Decimal("0"), maximum=Decimal("99999999.99")):
        v = self._raw(key)
        if not v:
            if required:
                return self._fail(key, label, "is required")
            self.data[key] = None
            return None
        try:
            n = Decimal(v)
        except InvalidOperation:
            return self._fail(key, label, "must be a number")
        if not n.is_finite() or n < minimum or n > maximum:
            return self._fail(key, label, f"must be between {minimum} and {maximum}")
        self.data[key] = n.quantize(Decimal("0.01"))
        return self.data[key]

    @property
    def ok(self):
        return not self.errors
