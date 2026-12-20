"""Thin data-access layer.

Loads named SQL files from sql/ and runs them against the warehouse. SQLite by
default; the same queries run on the PostgreSQL warehouse if you point
REPORTING_DB at a DSN (see README). Returns (columns, rows) so the rest of the
pipeline never touches the driver directly.
"""
from __future__ import annotations
import sqlite3
from pathlib import Path

from .config import DB_PATH, SQL_DIR


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def load_sql(name: str) -> str:
    """Read a query from sql/<name>.sql."""
    path = SQL_DIR / f"{name}.sql"
    return path.read_text()


def run(name: str, params: dict | None = None, conn: sqlite3.Connection | None = None):
    """Run a named query; return (columns, list[dict])."""
    own = conn is None
    conn = conn or get_connection()
    try:
        cur = conn.execute(load_sql(name), params or {})
        cols = [d[0] for d in cur.description]
        rows = [dict(r) for r in cur.fetchall()]
        return cols, rows
    finally:
        if own:
            conn.close()


def run_scalar_dict(name: str, params: dict | None = None,
                    conn: sqlite3.Connection | None = None) -> dict:
    """Run a query expected to return a single row; return it as a dict."""
    _, rows = run(name, params, conn)
    return rows[0] if rows else {}
