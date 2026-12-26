"""Small SQLite storage layer. The database is a single file (DB_PATH)."""
import os
import secrets
import sqlite3
import string
from contextlib import closing

ALPHABET = string.ascii_letters + string.digits


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(os.getenv("DB_PATH", "linklite.db"), timeout=5)
    conn.row_factory = sqlite3.Row
    # With WAL, NORMAL does not wait for the disk on every click. A power cut may
    # lose the last clicks, but it cannot damage the database.
    conn.execute("PRAGMA synchronous = NORMAL")
    return conn


def init() -> None:
    with closing(_connect()) as conn, conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS links (
                   code   TEXT PRIMARY KEY,
                   url    TEXT NOT NULL,
                   clicks INTEGER NOT NULL DEFAULT 0
               )"""
        )


def ping() -> None:
    """Raise sqlite3.Error when the database cannot be used."""
    with closing(_connect()) as conn:
        conn.execute("SELECT count(*) FROM links").fetchone()


def add(url: str) -> str:
    code = "".join(secrets.choice(ALPHABET) for _ in range(6))
    with closing(_connect()) as conn, conn:
        conn.execute("INSERT INTO links (code, url) VALUES (?, ?)", (code, url))
    return code


def get_url(code: str) -> str | None:
    with closing(_connect()) as conn:
        row = conn.execute("SELECT url FROM links WHERE code = ?", (code,)).fetchone()
    return row["url"] if row else None


def count_click(code: str) -> None:
    with closing(_connect()) as conn, conn:
        conn.execute("UPDATE links SET clicks = clicks + 1 WHERE code = ?", (code,))


def latest(limit: int = 10) -> list[dict]:
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT code, url, clicks FROM links ORDER BY rowid DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]
