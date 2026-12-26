"""All SQL lives here, so the routes never touch the database directly."""

import sqlite3
from datetime import UTC, datetime, timedelta

from .schemas import Status, TaskInput

SESSION_LIFETIME = timedelta(hours=12)


class EmailTaken(Exception):
    pass


class UserRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def create(self, email: str, password_hash: str) -> int:
        try:
            with self.connection:
                return self.connection.execute(
                    "INSERT INTO users (email, password_hash) VALUES (?, ?)", (email, password_hash)
                ).lastrowid
        except sqlite3.IntegrityError as error:
            raise EmailTaken(email) from error

    def by_email(self, email: str) -> sqlite3.Row | None:
        return self.connection.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

    def open_session(self, user_id: int, token_hash: str) -> None:
        expires_at = (datetime.now(UTC) + SESSION_LIFETIME).isoformat()
        with self.connection:
            self.connection.execute(
                "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                (token_hash, user_id, expires_at),
            )

    def by_session(self, token_hash: str) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT users.* FROM users JOIN sessions ON sessions.user_id = users.id "
            "WHERE token_hash = ? AND expires_at > ?",
            (token_hash, datetime.now(UTC).isoformat()),
        ).fetchone()

    def close_session(self, token_hash: str) -> None:
        with self.connection:
            self.connection.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))


class TaskRepository:
    """Every query filters on user_id, so users can only reach their own tasks."""

    def __init__(self, connection: sqlite3.Connection, user_id: int):
        self.connection = connection
        self.user_id = user_id

    def create(self, task: TaskInput) -> sqlite3.Row:
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO tasks (user_id, title, status, due) VALUES (?, ?, ?, ?)",
                (self.user_id, task.title, task.status.value, _iso(task)),
            )
        return self.get(cursor.lastrowid)

    def get(self, task_id: int) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM tasks WHERE id = ? AND user_id = ?", (task_id, self.user_id)
        ).fetchone()

    def list(self, status: Status | None, limit: int, offset: int) -> list[sqlite3.Row]:
        value = status.value if status else None
        return self.connection.execute(
            "SELECT * FROM tasks WHERE user_id = ? AND (? IS NULL OR status = ?) "
            "ORDER BY due IS NULL, due, id LIMIT ? OFFSET ?",
            (self.user_id, value, value, limit, offset),
        ).fetchall()

    def update(self, task_id: int, task: TaskInput) -> sqlite3.Row | None:
        with self.connection:
            self.connection.execute(
                "UPDATE tasks SET title = ?, status = ?, due = ? WHERE id = ? AND user_id = ?",
                (task.title, task.status.value, _iso(task), task_id, self.user_id),
            )
        return self.get(task_id)

    def delete(self, task_id: int) -> bool:
        with self.connection:
            cursor = self.connection.execute(
                "DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, self.user_id)
            )
        return cursor.rowcount == 1


def _iso(task: TaskInput) -> str | None:
    return task.due.isoformat() if task.due else None
