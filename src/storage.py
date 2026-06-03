"""SQLite database layer for job offer classification."""

import os
import sqlite3
from datetime import datetime, timezone
from typing import Optional

from config.settings import settings


def _get_connection() -> sqlite3.Connection:
    """Return a configured sqlite3 connection."""
    conn = sqlite3.connect(settings.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create tables if they do not exist."""
    os.makedirs(os.path.dirname(settings.DB_PATH) or ".", exist_ok=True)

    conn = _get_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS emails (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                message_id       TEXT UNIQUE NOT NULL,
                date             TEXT,
                sender           TEXT,
                subject          TEXT,
                body_snippet     TEXT,
                raw_llm_response TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS classifications (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                email_id         INTEGER UNIQUE REFERENCES emails(id),
                level            TEXT,
                category         TEXT,
                confidence       REAL,
                classified_at    TEXT
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def is_known_message(message_id: str) -> bool:
    """Return True when *message_id* is already stored."""
    conn = _get_connection()
    try:
        cursor = conn.execute(
            "SELECT 1 FROM emails WHERE message_id = ?", (message_id,)
        )
        return cursor.fetchone() is not None
    finally:
        conn.close()


def insert_email(
    message_id: str,
    date: str,
    sender: str,
    subject: str,
    body_snippet: str,
) -> int:
    """Insert an email row and return the new row id."""
    with _get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO emails (message_id, date, sender, subject, body_snippet)
            VALUES (?, ?, ?, ?, ?)
            """,
            (message_id, date, sender, subject, body_snippet),
        )
        return cursor.lastrowid


def update_raw_llm_response(email_id: int, raw: str) -> None:
    """Write the raw LLM JSON response back to the email row."""
    with _get_connection() as conn:
        conn.execute(
            "UPDATE emails SET raw_llm_response = ? WHERE id = ?",
            (raw, email_id),
        )


def insert_classification(
    email_id: int,
    level: str,
    category: str,
    confidence: float,
) -> None:
    """Insert a classification row with the current UTC timestamp."""
    classified_at = datetime.now(timezone.utc).isoformat()
    with _get_connection() as conn:
        conn.execute(
            """
            INSERT INTO classifications (email_id, level, category, confidence, classified_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (email_id, level, category, confidence, classified_at),
        )


def _rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict]:
    """Convert sqlite3.Row objects to plain dicts."""
    if not rows:
        return []
    keys = [description[0] for description in rows[0].__dict__.keys()]
    return [
        {col: row[idx] for idx, col in enumerate([d[0] for d in rows[0].keys()])}
        for row in rows
    ]


def get_all_classified() -> list[dict]:
    """Join emails and classifications; return every classified row as a dict."""
    conn = _get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                e.id AS email_id,
                e.message_id,
                e.date,
                e.sender,
                e.subject,
                e.body_snippet,
                e.raw_llm_response,
                c.level,
                c.category,
                c.confidence,
                c.classified_at
            FROM emails e
            JOIN classifications c ON c.email_id = e.id
            """
        ).fetchall()

        result = []
        for row in rows:
            result.append(
                {
                    "email_id": row["email_id"],
                    "message_id": row["message_id"],
                    "date": row["date"],
                    "sender": row["sender"],
                    "subject": row["subject"],
                    "body_snippet": row["body_snippet"],
                    "raw_llm_response": row["raw_llm_response"],
                    "level": row["level"],
                    "category": row["category"],
                    "confidence": row["confidence"],
                    "classified_at": row["classified_at"],
                }
            )
        return result
    finally:
        conn.close()


def get_unclassified_emails() -> list[dict]:
    """Return emails that have no matching classification row."""
    conn = _get_connection()
    try:
        rows = conn.execute(
            """
            SELECT id, message_id, date, sender, subject, body_snippet, raw_llm_response
            FROM emails
            WHERE id NOT IN (SELECT email_id FROM classifications)
            """
        ).fetchall()

        result = []
        for row in rows:
            result.append(
                {
                    "email_id": row["id"],
                    "message_id": row["message_id"],
                    "date": row["date"],
                    "sender": row["sender"],
                    "subject": row["subject"],
                    "body_snippet": row["body_snippet"],
                    "raw_llm_response": row["raw_llm_response"],
                }
            )
        return result
    finally:
        conn.close()
