from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class SQLiteStore:
    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS processed_events (
                event_key TEXT PRIMARY KEY,
                created_at TEXT NOT NULL
            )
            """
        )
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS questionnaire_answers (
                guild_id TEXT NOT NULL,
                member_id TEXT NOT NULL,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (guild_id, member_id, question)
            )
            """
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()

    def mark_event(self, event_key: str) -> bool:
        cursor = self.connection.execute(
            "INSERT OR IGNORE INTO processed_events (event_key, created_at) VALUES (?, ?)",
            (event_key, datetime.now(timezone.utc).isoformat()),
        )
        self.connection.commit()
        return cursor.rowcount == 1

    def forget_event(self, event_key: str) -> None:
        self.connection.execute("DELETE FROM processed_events WHERE event_key = ?", (event_key,))
        self.connection.commit()

    def save_answer(self, guild_id: str, member_id: str, question: str, answer: str) -> None:
        self.connection.execute(
            """
            INSERT INTO questionnaire_answers (guild_id, member_id, question, answer, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (guild_id, member_id, question) DO UPDATE SET
                answer = excluded.answer,
                updated_at = excluded.updated_at
            """,
            (guild_id, member_id, question, answer, datetime.now(timezone.utc).isoformat()),
        )
        self.connection.commit()

    def get_answers(self, guild_id: str, member_id: str) -> dict[str, str]:
        rows = self.connection.execute(
            "SELECT question, answer FROM questionnaire_answers WHERE guild_id = ? AND member_id = ?",
            (guild_id, member_id),
        ).fetchall()
        return {question: answer for question, answer in rows}

    def clear_answers(self, guild_id: str, member_id: str) -> None:
        self.connection.execute(
            "DELETE FROM questionnaire_answers WHERE guild_id = ? AND member_id = ?",
            (guild_id, member_id),
        )
        self.connection.commit()
