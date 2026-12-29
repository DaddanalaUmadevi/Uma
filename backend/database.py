import os
import sqlite3
from pathlib import Path
from typing import Any


DB_PATH = Path(os.getenv("DATABASE_PATH", Path(__file__).with_name("tasks.db")))


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                task TEXT NOT NULL,
                status TEXT NOT NULL,
                progress INTEGER NOT NULL DEFAULT 0,
                plan TEXT NOT NULL DEFAULT '[]',
                result TEXT,
                error TEXT,
                demo_mode INTEGER NOT NULL DEFAULT 0,
                requires_approval INTEGER NOT NULL DEFAULT 0,
                approved INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )


def create_task(task: dict[str, Any]) -> None:
    with _connect() as connection:
        connection.execute(
            """
            INSERT INTO tasks
                (id, task, status, progress, plan, result, error, demo_mode,
                 requires_approval, approved, created_at, updated_at)
            VALUES
                (:id, :task, :status, :progress, :plan, :result, :error, :demo_mode,
                 :requires_approval, :approved, :created_at, :updated_at)
            """,
            task,
        )


def update_task(task_id: str, **fields: Any) -> None:
    allowed = {
        "status", "progress", "plan", "result", "error", "demo_mode",
        "requires_approval", "approved", "updated_at",
    }
    if not fields or not fields.keys() <= allowed:
        raise ValueError("Invalid task update fields")
    assignments = ", ".join(f"{field} = :{field}" for field in fields)
    values = {**fields, "id": task_id}
    with _connect() as connection:
        cursor = connection.execute(
            f"UPDATE tasks SET {assignments} WHERE id = :id",
            values,
        )
        if cursor.rowcount == 0:
            raise KeyError(f"Task not found: {task_id}")


def get_task(task_id: str) -> dict[str, Any] | None:
    with _connect() as connection:
        row = connection.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return _to_dict(row) if row else None


def list_tasks(limit: int = 20) -> list[dict[str, Any]]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [_to_dict(row) for row in rows]


def _to_dict(row: sqlite3.Row) -> dict[str, Any]:
    task = dict(row)
    task["demo_mode"] = bool(task["demo_mode"])
    task["requires_approval"] = bool(task["requires_approval"])
    task["approved"] = bool(task["approved"])
    return task
