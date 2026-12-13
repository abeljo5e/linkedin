import os
import sqlite3
from pathlib import Path

DB_PATH = os.getenv("DATABASE_PATH", "/data/linkedin_tokens.sqlite3")


def _connect():
    path = Path(DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path))
    connection.execute(
        """CREATE TABLE IF NOT EXISTS token_store (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            token TEXT NOT NULL,
            expires_at INTEGER NOT NULL
        )"""
    )
    return connection


def save_token(token: str, expires_at: int):
    with _connect() as db:
        db.execute(
            "INSERT OR REPLACE INTO token_store (id, token, expires_at) VALUES (1, ?, ?)",
            (token, expires_at),
        )


def load_token():
    with _connect() as db:
        row = db.execute("SELECT token, expires_at FROM token_store WHERE id = 1").fetchone()
    return {"token": row[0], "expires_at": row[1]} if row else None


def clear_token():
    with _connect() as db:
        db.execute("DELETE FROM token_store WHERE id = 1")
