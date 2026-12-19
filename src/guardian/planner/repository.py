"""Date-specific task plans stored in SQLite."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from guardian.database.connection import open_database
from guardian.planner.models import DailyPlan, PlannedTask


class PlannerRepository:
    """Create and manage daily plans without collecting activity data."""

    def __init__(self, database_path: Path | str | None = None) -> None:
        self._database_path = Path(database_path) if database_path is not None else None

    def get_plan(self, plan_date: date) -> DailyPlan:
        plan_date = _validate_date(plan_date)
        with closing(open_database(self._database_path)) as connection:
            rows = connection.execute(
                """
                SELECT tasks.id, tasks.title, tasks.planned_minutes, tasks.position,
                       tasks.is_complete, tasks.is_current
                FROM tasks
                JOIN daily_plans ON daily_plans.id = tasks.plan_id
                WHERE daily_plans.plan_date = ?
                ORDER BY tasks.position
                """,
                (plan_date.isoformat(),),
            ).fetchall()

        tasks = tuple(_row_to_task(row) for row in rows)
        return DailyPlan(plan_date=plan_date, tasks=tasks)

    def add_task(self, plan_date: date, title: str, planned_minutes: int) -> int:
        date_text = _validate_date(plan_date).isoformat()
        normalized_title = _validate_title(title)
        duration = _validate_duration(planned_minutes)

        with closing(open_database(self._database_path)) as connection:
            with connection:
                connection.execute(
                    "INSERT INTO daily_plans (plan_date) VALUES (?) "
                    "ON CONFLICT(plan_date) DO NOTHING",
                    (date_text,),
                )
                plan_id = connection.execute(
                    "SELECT id FROM daily_plans WHERE plan_date = ?", (date_text,)
                ).fetchone()["id"]
                position = connection.execute(
                    "SELECT COALESCE(MAX(position) + 1, 0) FROM tasks WHERE plan_id = ?",
                    (plan_id,),
                ).fetchone()[0]
                task_id = connection.execute(
                    """
                    INSERT INTO tasks (plan_id, title, planned_minutes, position)
                    VALUES (?, ?, ?, ?)
                    """,
                    (plan_id, normalized_title, duration, position),
                ).lastrowid

        return int(task_id)

    def edit_task(self, task_id: int, title: str, planned_minutes: int) -> None:
        normalized_title = _validate_title(title)
        duration = _validate_duration(planned_minutes)
        _validate_task_id(task_id)

        with closing(open_database(self._database_path)) as connection:
            with connection:
                cursor = connection.execute(
                    "UPDATE tasks SET title = ?, planned_minutes = ? WHERE id = ?",
                    (normalized_title, duration, task_id),
                )
                if cursor.rowcount == 0:
                    raise KeyError(f"Task {task_id} was not found")

    def delete_task(self, task_id: int) -> None:
        _validate_task_id(task_id)
        with closing(open_database(self._database_path)) as connection:
            with connection:
                row = connection.execute(
                    "SELECT plan_id FROM tasks WHERE id = ?", (task_id,)
                ).fetchone()
                if row is None:
                    raise KeyError(f"Task {task_id} was not found")

                plan_id = row["plan_id"]
                connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
                remaining_ids = [
                    item["id"]
                    for item in connection.execute(
                        "SELECT id FROM tasks WHERE plan_id = ? ORDER BY position",
                        (plan_id,),
                    ).fetchall()
                ]
                _write_order(connection, plan_id, remaining_ids)

    def reorder_task(self, task_id: int, new_position: int) -> None:
        _validate_task_id(task_id)
        if type(new_position) is not int:
            raise TypeError("Task position must be an integer")

        with closing(open_database(self._database_path)) as connection:
            with connection:
                row = connection.execute(
                    "SELECT plan_id FROM tasks WHERE id = ?", (task_id,)
                ).fetchone()
                if row is None:
                    raise KeyError(f"Task {task_id} was not found")

                plan_id = row["plan_id"]
                task_ids = [
                    item["id"]
                    for item in connection.execute(
                        "SELECT id FROM tasks WHERE plan_id = ? ORDER BY position",
                        (plan_id,),
                    ).fetchall()
                ]
                if not 0 <= new_position < len(task_ids):
                    raise ValueError("Task position is outside the plan")

                task_ids.remove(task_id)
                task_ids.insert(new_position, task_id)
                _write_order(connection, plan_id, task_ids)

    def set_task_complete(self, task_id: int, is_complete: bool) -> None:
        _validate_task_id(task_id)
        if type(is_complete) is not bool:
            raise TypeError("Completion state must be a bool")

        with closing(open_database(self._database_path)) as connection:
            with connection:
                cursor = connection.execute(
                    """
                    UPDATE tasks
                    SET is_complete = ?,
                        is_current = CASE WHEN ? = 1 THEN 0 ELSE is_current END
                    WHERE id = ?
                    """,
                    (int(is_complete), int(is_complete), task_id),
                )
                if cursor.rowcount == 0:
                    raise KeyError(f"Task {task_id} was not found")

    def set_current_task(self, task_id: int) -> None:
        _validate_task_id(task_id)
        with closing(open_database(self._database_path)) as connection:
            with connection:
                row = connection.execute(
                    "SELECT plan_id, is_complete FROM tasks WHERE id = ?", (task_id,)
                ).fetchone()
                if row is None:
                    raise KeyError(f"Task {task_id} was not found")
                if row["is_complete"]:
                    raise ValueError("A completed task cannot be the current task")

                connection.execute(
                    "UPDATE tasks SET is_current = 0 WHERE plan_id = ?", (row["plan_id"],)
                )
                connection.execute(
                    "UPDATE tasks SET is_current = 1 WHERE id = ?", (task_id,)
                )


def _validate_date(value: date) -> date:
    if type(value) is not date:
        raise TypeError("Plan date must be a datetime.date")
    return value


def _validate_title(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("Task title must be text")
    title = value.strip()
    if not title:
        raise ValueError("Task title cannot be empty")
    if len(title) > 200:
        raise ValueError("Task title must be 200 characters or fewer")
    return title


def _validate_duration(value: int) -> int:
    if type(value) is not int:
        raise TypeError("Planned duration must be an integer number of minutes")
    if not 1 <= value <= 1440:
        raise ValueError("Planned duration must be between 1 and 1440 minutes")
    return value


def _validate_task_id(value: int) -> None:
    if type(value) is not int or value < 1:
        raise ValueError("Task id must be a positive integer")


def _write_order(
    connection: sqlite3.Connection, plan_id: int, task_ids: list[int]
) -> None:
    if not task_ids:
        return
    max_position = connection.execute(
        "SELECT COALESCE(MAX(position), 0) FROM tasks WHERE plan_id = ?", (plan_id,)
    ).fetchone()[0]
    offset = max_position + len(task_ids) + 1
    connection.execute(
        "UPDATE tasks SET position = position + ? WHERE plan_id = ?",
        (offset, plan_id),
    )
    connection.executemany(
        "UPDATE tasks SET position = ? WHERE id = ?",
        [(position, task_id) for position, task_id in enumerate(task_ids)],
    )


def _row_to_task(row: sqlite3.Row) -> PlannedTask:
    return PlannedTask(
        id=row["id"],
        title=row["title"],
        planned_minutes=row["planned_minutes"],
        position=row["position"],
        is_complete=bool(row["is_complete"]),
        is_current=bool(row["is_current"]),
    )
