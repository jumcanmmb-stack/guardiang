"""Local persistence for monitoring sessions and activity events."""

from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from guardian.database.connection import open_database
from guardian.monitoring.models import ActivityCategory, ActivityEvent


class MonitoringRepository:
    """Store only app names, conservative categories, and timing metadata."""

    def __init__(self, database_path: Path | str | None = None) -> None:
        self._database_path = Path(database_path) if database_path is not None else None

    def start_session(self, started_at_utc: datetime) -> int:
        started_at = _format_utc(started_at_utc)
        with closing(open_database(self._database_path)) as connection:
            with connection:
                session_id = connection.execute(
                    """
                    INSERT INTO monitoring_sessions (started_at_utc, state)
                    VALUES (?, 'active')
                    """,
                    (started_at,),
                ).lastrowid
        return int(session_id)

    def set_session_state(self, session_id: int, state: str) -> None:
        if state not in {"active", "paused"}:
            raise ValueError("A live session state must be active or paused")
        with closing(open_database(self._database_path)) as connection:
            with connection:
                cursor = connection.execute(
                    "UPDATE monitoring_sessions SET state = ? "
                    "WHERE id = ? AND ended_at_utc IS NULL",
                    (state, session_id),
                )
                if cursor.rowcount == 0:
                    raise KeyError(f"Monitoring session {session_id} was not found")

    def end_session(self, session_id: int, ended_at_utc: datetime) -> None:
        ended_at = _format_utc(ended_at_utc)
        with closing(open_database(self._database_path)) as connection:
            with connection:
                cursor = connection.execute(
                    """
                    UPDATE monitoring_sessions
                    SET state = 'ended', ended_at_utc = ?
                    WHERE id = ? AND ended_at_utc IS NULL
                    """,
                    (ended_at, session_id),
                )
                if cursor.rowcount == 0:
                    raise KeyError(f"Monitoring session {session_id} was not found")

    def start_activity_event(
        self,
        session_id: int,
        app_name: str,
        started_at_utc: datetime,
        category: ActivityCategory = ActivityCategory.NEEDS_CHECKING,
        *,
        task_id: int | None = None,
    ) -> int:
        app_name = _validate_app_name(app_name)
        if not isinstance(category, ActivityCategory):
            raise TypeError("Activity category must be an ActivityCategory")
        timestamp = _format_utc(started_at_utc)
        with closing(open_database(self._database_path)) as connection:
            with connection:
                event_id = connection.execute(
                    """
                    INSERT INTO activity_events (
                        session_id, app_name, category, started_at_utc, ended_at_utc, task_id
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (session_id, app_name, category.value, timestamp, timestamp, task_id),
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
                        "UPDATE activity_events SET category = ?, category_reviewed = 1 WHERE id = ?",
                        (category.value, event_id),
                    )
                else:
                    connection.execute(
                        "UPDATE activity_events SET category = ? WHERE id = ? "
                        "AND category_reviewed = 0 AND started_at_utc = ?",
                        (category.value, event_id, _format_utc(automatic_at)),
                    )

    def update_activity_event(
        self,
        event_id: int,
        ended_at_utc: datetime,
        duration_seconds: int,
    ) -> None:
        if type(duration_seconds) is not int or duration_seconds < 0:
            raise ValueError("Activity duration must be a nonnegative integer")
        ended_at = _format_utc(ended_at_utc)
        with closing(open_database(self._database_path)) as connection:
            with connection:
                cursor = connection.execute(
                    """
                    UPDATE activity_events
                    SET ended_at_utc = ?, duration_seconds = ?
                    WHERE id = ?
                    """,
                    (ended_at, duration_seconds, event_id),
                )
                if cursor.rowcount == 0:
                    raise KeyError(f"Activity event {event_id} was not found")

    def recent_activity(self, limit: int = 100) -> tuple[ActivityEvent, ...]:
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("Activity limit must be from 1 to 1000")
        with closing(open_database(self._database_path)) as connection:
            rows = connection.execute(
                """
                SELECT id, session_id, app_name, category, started_at_utc,
                       ended_at_utc, duration_seconds, task_id
                FROM activity_events
                ORDER BY started_at_utc DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return tuple(_row_to_event(row) for row in rows)

    def activity_between(self, start: datetime, end: datetime) -> tuple[ActivityEvent, ...]:
        with closing(open_database(self._database_path)) as connection:
            rows = connection.execute(
                """
                SELECT id, session_id, app_name, category, started_at_utc,
                       ended_at_utc, duration_seconds, task_id
                FROM activity_events
                WHERE ended_at_utc > ? AND started_at_utc < ?
                ORDER BY started_at_utc, id
                """,
                (_format_utc(start), _format_utc(end)),
            ).fetchall()
        return tuple(_row_to_event(row) for row in rows)

    def close_unfinished_sessions(self) -> None:
        """End sessions left open by a crash at the last recorded sample time."""
        with closing(open_database(self._database_path)) as connection:
            with connection:
                sessions = connection.execute(
                    """
                    SELECT id, started_at_utc FROM monitoring_sessions
                    WHERE ended_at_utc IS NULL
                    """
                ).fetchall()
                for session in sessions:
                    last_activity = connection.execute(
                        """
                        SELECT MAX(ended_at_utc) FROM (
                            SELECT ended_at_utc FROM activity_events WHERE session_id = ?
                            UNION ALL
                            SELECT ended_at_utc FROM browser_events WHERE session_id = ?
                        )
                        """,
                        (session["id"], session["id"]),
                    ).fetchone()[0]
                    ended_at = last_activity or session["started_at_utc"]
                    connection.execute(
                        """
                        UPDATE monitoring_sessions
                        SET state = 'ended', ended_at_utc = ?
                        WHERE id = ? AND ended_at_utc IS NULL
                        """,
                        (ended_at, session["id"]),
                    )

    def clear_history(self) -> None:
        with closing(open_database(self._database_path)) as connection:
            with connection:
                connection.execute("DELETE FROM monitoring_sessions")


def _validate_app_name(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("App name must be text")
    app_name = value.strip()
    if not app_name:
        raise ValueError("App name cannot be empty")
    if len(app_name) > 100:
        raise ValueError("App name must be 100 characters or fewer")
    return app_name


def _format_utc(value: datetime) -> str:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Monitoring timestamps must include a timezone")
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")


def _row_to_event(row) -> ActivityEvent:
    return ActivityEvent(
        id=row["id"],
        session_id=row["session_id"],
        app_name=row["app_name"],
        category=ActivityCategory(row["category"]),
        started_at_utc=datetime.fromisoformat(row["started_at_utc"]),
        ended_at_utc=datetime.fromisoformat(row["ended_at_utc"]),
        duration_seconds=row["duration_seconds"],
        task_id=row["task_id"],
    )
