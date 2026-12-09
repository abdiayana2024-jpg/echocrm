import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator

from app.config import get_settings


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_db_path() -> str:
    return get_settings().database_path


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(get_db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                company TEXT DEFAULT '',
                role TEXT DEFAULT '',
                email TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                tags TEXT DEFAULT '[]',
                warmth TEXT DEFAULT 'warm',
                notes TEXT DEFAULT '',
                last_contacted_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                contact_id INTEGER NOT NULL,
                channel TEXT DEFAULT 'voice_note',
                summary TEXT NOT NULL,
                raw_transcript TEXT DEFAULT '',
                occurred_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS followups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                contact_id INTEGER,
                title TEXT NOT NULL,
                due_at TEXT NOT NULL,
                priority TEXT DEFAULT 'medium',
                status TEXT DEFAULT 'pending',
                draft_subject TEXT DEFAULT '',
                draft_message TEXT DEFAULT '',
                channel TEXT DEFAULT 'email',
                completed_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_contacts_user ON contacts(user_id);
            CREATE INDEX IF NOT EXISTS idx_interactions_contact ON interactions(contact_id);
            CREATE INDEX IF NOT EXISTS idx_followups_user_status ON followups(user_id, status, due_at);
            """
        )


def serialize_contact(row: sqlite3.Row) -> dict:
    tags = []
    if row["tags"]:
        try:
            tags = json.loads(row["tags"])
        except json.JSONDecodeError:
            tags = []
    return {
        "id": row["id"],
        "name": row["name"],
        "company": row["company"] or "",
        "role": row["role"] or "",
        "email": row["email"] or "",
        "phone": row["phone"] or "",
        "tags": tags,
        "warmth": row["warmth"] or "warm",
        "notes": row["notes"] or "",
        "last_contacted_at": row["last_contacted_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def serialize_interaction(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "contact_id": row["contact_id"],
        "channel": row["channel"],
        "summary": row["summary"],
        "raw_transcript": row["raw_transcript"] or "",
        "occurred_at": row["occurred_at"],
        "created_at": row["created_at"],
    }


def serialize_followup(row: sqlite3.Row) -> dict:
    keys = row.keys()
    return {
        "id": row["id"],
        "contact_id": row["contact_id"],
        "contact_name": row["contact_name"] if "contact_name" in keys else None,
        "contact_email": row["contact_email"] if "contact_email" in keys else None,
        "contact_phone": row["contact_phone"] if "contact_phone" in keys else None,
        "title": row["title"],
        "due_at": row["due_at"],
        "priority": row["priority"],
        "status": row["status"],
        "draft_subject": row["draft_subject"] or "",
        "draft_message": row["draft_message"] or "",
        "channel": row["channel"] or "email",
        "completed_at": row["completed_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
