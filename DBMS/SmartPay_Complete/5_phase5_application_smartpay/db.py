"""Database access layer. Every query is parameterized; SQL text never contains user input.

Three connection pools, one per MySQL account:
    auth -> smartpay_auth  (login lookups only)
    hr   -> smartpay_hr    (HR/Admin portal)
    emp  -> smartpay_emp   (employee self-service procedures only)
"""
import re
from contextlib import contextmanager

import mysql.connector
from mysql.connector import Error, pooling

from config import Config

Error = Error          # re-exported so routes can `except db.Error`
_pools = {}
_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _pool(kind):
    if kind not in _pools:
        user, password = Config.DB_ACCOUNTS[kind]
        cfg = dict(user=user, password=password, database=Config.DB_NAME, autocommit=True,
                   charset="utf8mb4", connection_timeout=10)
        if Config.DB_SOCKET:
            cfg["unix_socket"] = Config.DB_SOCKET
        else:
            cfg.update(host=Config.DB_HOST, port=Config.DB_PORT)
        _pools[kind] = pooling.MySQLConnectionPool(pool_name=f"smartpay_{kind}",
                                                   pool_size=Config.DB_POOL_SIZE, **cfg)
    return _pools[kind]


def reset_pools():
    """Used by tests after configuration changes."""
    _pools.clear()


@contextmanager
def connection(kind):
    conn = _pool(kind).get_connection()
    try:
        yield conn
    finally:
        conn.close()          # returns the connection to the pool


def fetch_all(kind, sql, params=None):
    with connection(kind) as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params or ())
        rows = cur.fetchall()
        cur.close()
        return rows


def fetch_one(kind, sql, params=None):
    rows = fetch_all(kind, sql, params)
    return rows[0] if rows else None


def execute(kind, sql, params=None):
    """Run one INSERT/UPDATE/DELETE. Returns (rowcount, lastrowid)."""
    with connection(kind) as conn:
        cur = conn.cursor()
        cur.execute(sql, params or ())
        result = (cur.rowcount, cur.lastrowid)
        cur.close()
        return result


def call(kind, procedure, args=(), out_vars=()):
    """CALL a stored procedure with bound parameters.

    `procedure` and `out_vars` are fixed names written in our own code (validated anyway);
    all values travel as bound parameters. Returns (rows_of_first_result_set, out_values_dict).
    """
    if not _NAME_RE.match(procedure) or not all(_NAME_RE.match(v) for v in out_vars):
        raise ValueError("invalid routine or variable name")
    markers = ["%s"] * len(args) + [f"@o_{v}" for v in out_vars]
    with connection(kind) as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute(f"CALL {procedure}({', '.join(markers)})", tuple(args))
        rows = cur.fetchall() if cur.with_rows else []
        while cur.nextset():
            pass
        outs = {}
        if out_vars:
            cur.execute("SELECT " + ", ".join(f"@o_{v} AS {v}" for v in out_vars))
            outs = cur.fetchone() or {}
        cur.close()
        return rows, outs


@contextmanager
def transaction(kind):
    """Several statements as one atomic unit: commit on success, rollback on any error."""
    with connection(kind) as conn:
        conn.start_transaction()
        cur = conn.cursor()
        try:
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()
