"""SQLite storage for tasks created through the MCP server."""

from __future__ import annotations

import sqlite3
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


def _connect(path: str) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            due_date TEXT,
            created_at TEXT NOT NULL
        )
        """
    )
    return connection


class TaskStore:
    """Small persistent task list. One connection per call keeps the subprocess simple."""

    def __init__(self, path: str) -> None:
        self.path = path
        with _connect(path):
            pass

    def create_task(
        self,
        title: str,
        description: str | None = None,
        due_date: str | None = None,
    ) -> dict[str, Any]:
        cleaned = title.strip()
        if not cleaned:
            raise ValueError("title is required")
        due_date = _blank_to_none(due_date)
        if due_date is not None:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", due_date):
                raise ValueError("due_date must be a valid date in YYYY-MM-DD format")
            try:
                date.fromisoformat(due_date)
            except ValueError:
                raise ValueError("due_date must be a valid date in YYYY-MM-DD format") from None
        created_at = datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds")
        with _connect(self.path) as connection:
            cursor = connection.execute(
                """
                INSERT INTO tasks (title, description, due_date, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (cleaned, _blank_to_none(description), due_date, created_at),
            )
            task_id = int(cursor.lastrowid)
        return self.get_task(task_id)

    def get_task(self, task_id: int) -> dict[str, Any]:
        with _connect(self.path) as connection:
            row = connection.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            raise KeyError(f"task {task_id} not found")
        return _row_to_dict(row)

    def list_tasks(self) -> list[dict[str, Any]]:
        with _connect(self.path) as connection:
            rows = connection.execute("SELECT * FROM tasks ORDER BY id DESC").fetchall()
        return [_row_to_dict(row) for row in rows]


def _blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "title": row["title"],
        "description": row["description"],
        "due_date": row["due_date"],
        "created_at": row["created_at"],
    }
