import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .config import settings


def _connect() -> sqlite3.Connection:
    Path(settings.db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(settings.db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS packages (
                tracking_number TEXT PRIMARY KEY,
                friendly_name TEXT,
                carrier INTEGER,
                status TEXT,
                info_text TEXT,
                location TEXT,
                event_at TEXT,
                first_seen_at TEXT NOT NULL,
                last_checked_at TEXT,
                archived INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tracking_number TEXT NOT NULL,
                status TEXT,
                info_text TEXT,
                location TEXT,
                event_at TEXT,
                recorded_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )


def get_package(tracking_number: str) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM packages WHERE tracking_number = ?", (tracking_number,)
        ).fetchone()
        return dict(row) if row else None


def get_all_packages(include_archived: bool = False) -> list[dict]:
    query = "SELECT * FROM packages"
    if not include_archived:
        query += " WHERE archived = 0"
    query += " ORDER BY last_checked_at DESC"
    with _connect() as conn:
        rows = conn.execute(query).fetchall()
        return [dict(row) for row in rows]


def save_package(
    tracking_number: str,
    friendly_name: str | None,
    carrier,
    status: str,
    info_text: str | None,
    location: str | None,
    event_at: str | None,
    checked_at: str,
) -> None:
    first_seen_at = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO packages (
                tracking_number, friendly_name, carrier, status, info_text,
                location, event_at, first_seen_at, last_checked_at, archived
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            ON CONFLICT(tracking_number) DO UPDATE SET
                friendly_name = excluded.friendly_name,
                carrier = excluded.carrier,
                status = excluded.status,
                info_text = excluded.info_text,
                location = excluded.location,
                event_at = excluded.event_at,
                last_checked_at = excluded.last_checked_at
            """,
            (
                tracking_number,
                friendly_name,
                carrier,
                status,
                info_text,
                location,
                event_at,
                first_seen_at,
                checked_at,
            ),
        )


def add_history(
    tracking_number: str,
    status: str,
    info_text: str | None,
    location: str | None,
    event_at: str | None,
) -> None:
    recorded_at = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO history (tracking_number, status, info_text, location, event_at, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (tracking_number, status, info_text, location, event_at, recorded_at),
        )


def get_history(tracking_number: str) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM history
            WHERE tracking_number = ?
            ORDER BY recorded_at DESC, id DESC
            """,
            (tracking_number,),
        ).fetchall()
        return [dict(row) for row in rows]


def mark_archived(tracking_number: str) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE packages SET archived = 1 WHERE tracking_number = ?",
            (tracking_number,),
        )


def get_settings() -> dict[str, str]:
    with _connect() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        return {row["key"]: row["value"] for row in rows}


def set_settings(values: dict[str, str]) -> None:
    if not values:
        return
    with _connect() as conn:
        conn.executemany(
            """
            INSERT INTO settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            list(values.items()),
        )
