"""Persist sanitized browser hosts and their active duration."""

from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from guardian.browser.models import BrowserEvent
from guardian.database.connection import open_database
from guardian.monitoring.models import ActivityCategory


class BrowserRepository:
    """Store website hostnames only; paths and URL parameters are never accepted."""

    def __init__(self, database_path: Path | str | None = None) -> None:
        self._database_path = Path(database_path) if database_path is not None else None

    def start_event(
        self, session_id: int, host: str, started_at_utc: datetime, *,
        task_id: int | None = None,
    ) -> int:
        host = _validate_host(host)
        started_at = _format_utc(started_at_utc)
        with closing(open_database(self._database_path)) as connection:
            with connection:
                event_id = connection.execute(
                    """
                    INSERT INTO browser_events (
                        session_id, host, category, started_at_utc, ended_at_utc, task_id
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        session_id,
                        host,
                        ActivityCategory.NEEDS_CHECKING.value,
                        started_at,
                        started_at,
                        task_id,
                    ),
                ).lastrowid
        return int(event_id)

    def set_category(
        self, event_id: int, category: ActivityCategory, *,
        automatic_at: datetime | None = None,
    ) -> None:
        """Save a review, or apply a result only while the event is unreviewed."""
        if not isinstance(category, ActivityCategory):
            raise TypeError("Activity category must be an ActivityCategory")
        with closing(open_database(self._database_path)) as connection:
            with connection:
                if automatic_at is None:
                    connection.execute(
                        "UPDATE browser_events SET category = ?, category_reviewed = 1 WHERE id = ?",
                        (category.value, event_id),
                    )
                else:
                    connection.execute(
                        "UPDATE browser_events SET category = ? WHERE id = ? "
                        "AND category_reviewed = 0 AND started_at_utc = ?",
                        (category.value, event_id, _format_utc(automatic_at)),
                    )

    def update_event(
        self, event_id: int, ended_at_utc: datetime, duration_seconds: int
    ) -> None:
        if type(duration_seconds) is not int or duration_seconds < 0:
            raise ValueError("Browser activity duration must be a nonnegative integer")
        ended_at = _format_utc(ended_at_utc)
        with closing(open_database(self._database_path)) as connection:
            with connection:
                cursor = connection.execute(
                    """
                    UPDATE browser_events
                    SET ended_at_utc = ?, duration_seconds = ?
                    WHERE id = ?
                    """,
                    (ended_at, duration_seconds, event_id),
                )
                if cursor.rowcount == 0:
                    raise KeyError(f"Browser activity event {event_id} was not found")

    def recent_activity(self, limit: int = 1000) -> tuple[BrowserEvent, ...]:
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("Browser activity limit must be from 1 to 1000")
        with closing(open_database(self._database_path)) as connection:
            rows = connection.execute(
                """
                SELECT id, session_id, host, category, started_at_utc,
                       ended_at_utc, duration_seconds, task_id
                FROM browser_events
                ORDER BY started_at_utc DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return tuple(_row_to_event(row) for row in rows)

    def activity_between(self, start: datetime, end: datetime) -> tuple[BrowserEvent, ...]:
        with closing(open_database(self._database_path)) as connection:
            rows = connection.execute(
                """
                SELECT id, session_id, host, category, started_at_utc,
                       ended_at_utc, duration_seconds, task_id
                FROM browser_events
                WHERE ended_at_utc > ? AND started_at_utc < ?
                ORDER BY started_at_utc, id
                """,
                (_format_utc(start), _format_utc(end)),
            ).fetchall()
        return tuple(_row_to_event(row) for row in rows)

    def clear_history(self) -> None:
        with closing(open_database(self._database_path)) as connection:
            with connection:
                connection.execute("DELETE FROM monitoring_sessions")


def _row_to_event(row) -> BrowserEvent:
    return BrowserEvent(
        id=row["id"],
        session_id=row["session_id"],
        host=row["host"],
        category=ActivityCategory(row["category"]),
        started_at_utc=datetime.fromisoformat(row["started_at_utc"]),
        ended_at_utc=datetime.fromisoformat(row["ended_at_utc"]),
        duration_seconds=row["duration_seconds"],
        task_id=row["task_id"],
    )


def _validate_host(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("Browser host must be text")
    host = value.strip().lower().rstrip(".")
    if not host or len(host) > 253 or any(char in host for char in "/\\:@?#"):
        raise ValueError("Browser host must be a hostname without URL details")
    if any(not label or len(label) > 63 for label in host.split(".")):
        raise ValueError("Browser host has an invalid label")
    return host


def _format_utc(value: datetime) -> str:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Browser activity timestamps must include a timezone")
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")
