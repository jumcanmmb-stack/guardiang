"""Initial database schema and version handling."""

from __future__ import annotations

import sqlite3

SCHEMA_VERSION = 5
DEFAULT_SETTINGS = {
    "cloud_ai_enabled": False,
    "webcam_enabled": False,
}


def initialize_schema(connection: sqlite3.Connection) -> None:
    """Create or safely upgrade Guardian's local schema."""
    current_version = connection.execute("PRAGMA user_version").fetchone()[0]
    if current_version > SCHEMA_VERSION:
        raise RuntimeError(
            f"Database schema version {current_version} is newer than this app supports "
            f"(version {SCHEMA_VERSION})."
        )

    if current_version == SCHEMA_VERSION:
        return

    with connection:
        if current_version == 0:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            connection.executemany(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO NOTHING",
                [(key, _serialize_bool(value)) for key, value in DEFAULT_SETTINGS.items()],
            )

        if current_version < 2:
            _create_planner_tables(connection)

        if current_version < 3:
            _create_monitoring_tables(connection)

        if current_version < 4:
            _create_browser_tables(connection)

        if current_version < 5:
            # The old preference was a placeholder. Require a new opt in for cloud use.
            connection.execute(
                "UPDATE settings SET value = 'false' WHERE key = 'cloud_ai_enabled'"
            )
            for table in ("activity_events", "browser_events"):
                connection.execute(
                    f"ALTER TABLE {table} ADD COLUMN task_id INTEGER "
                    "REFERENCES tasks(id) ON DELETE SET NULL"
                )
                connection.execute(
                    f"ALTER TABLE {table} ADD COLUMN category_reviewed INTEGER "
                    "NOT NULL DEFAULT 0 CHECK (category_reviewed IN (0, 1))"
                )

        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def _create_planner_tables(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS daily_plans (
            id INTEGER PRIMARY KEY,
            plan_date TEXT NOT NULL UNIQUE
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY,
            plan_id INTEGER NOT NULL REFERENCES daily_plans(id) ON DELETE CASCADE,
            title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 200),
            planned_minutes INTEGER NOT NULL CHECK (planned_minutes BETWEEN 1 AND 1440),
            position INTEGER NOT NULL CHECK (position >= 0),
            is_complete INTEGER NOT NULL DEFAULT 0 CHECK (is_complete IN (0, 1)),
            is_current INTEGER NOT NULL DEFAULT 0 CHECK (is_current IN (0, 1)),
            UNIQUE (plan_id, position)
        )
        """
    )
    connection.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS one_current_task_per_plan
        ON tasks (plan_id) WHERE is_current = 1
        """
    )


def _create_monitoring_tables(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS monitoring_sessions (
            id INTEGER PRIMARY KEY,
            started_at_utc TEXT NOT NULL,
            ended_at_utc TEXT,
            state TEXT NOT NULL CHECK (state IN ('active', 'paused', 'ended'))
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS activity_events (
            id INTEGER PRIMARY KEY,
            session_id INTEGER NOT NULL
                REFERENCES monitoring_sessions(id) ON DELETE CASCADE,
            app_name TEXT NOT NULL CHECK (length(trim(app_name)) BETWEEN 1 AND 100),
            category TEXT NOT NULL DEFAULT 'Needs checking'
                CHECK (category IN ('Productive', 'Needs checking', 'Likely distraction')),
            started_at_utc TEXT NOT NULL,
            ended_at_utc TEXT NOT NULL,
            duration_seconds INTEGER NOT NULL DEFAULT 0 CHECK (duration_seconds >= 0)
        )
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS activity_events_recent
        ON activity_events (started_at_utc DESC, id DESC)
        """
    )


def _create_browser_tables(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS browser_events (
            id INTEGER PRIMARY KEY,
            session_id INTEGER NOT NULL
                REFERENCES monitoring_sessions(id) ON DELETE CASCADE,
            host TEXT NOT NULL CHECK (length(trim(host)) BETWEEN 1 AND 253),
            category TEXT NOT NULL DEFAULT 'Needs checking'
                CHECK (category IN ('Productive', 'Needs checking', 'Likely distraction')),
            started_at_utc TEXT NOT NULL,
            ended_at_utc TEXT NOT NULL,
            duration_seconds INTEGER NOT NULL DEFAULT 0 CHECK (duration_seconds >= 0)
        )
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS browser_events_recent
        ON browser_events (started_at_utc DESC, id DESC)
        """
    )


def _serialize_bool(value: bool) -> str:
    return "true" if value else "false"
