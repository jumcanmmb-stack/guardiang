"""Tests for SQLite initialization and storage paths."""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from guardian.database.connection import open_database
from guardian.database.schema import SCHEMA_VERSION
from guardian.paths import get_database_path


class DatabaseTests(unittest.TestCase):
    def test_initialization_is_idempotent_and_seeds_safe_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "guardian.sqlite3"
            first = open_database(database_path)
            first.close()

            second = open_database(database_path)
            try:
                version = second.execute("PRAGMA user_version").fetchone()[0]
                settings = dict(second.execute("SELECT key, value FROM settings"))
            finally:
                second.close()

        self.assertEqual(version, SCHEMA_VERSION)
        self.assertEqual(settings, {"cloud_ai_enabled": "false", "webcam_enabled": "false"})

    def test_phase_one_database_migrates_with_cloud_opt_in_reset(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "guardian.sqlite3"
            connection = sqlite3.connect(database_path)
            connection.execute(
                "CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            connection.execute(
                "INSERT INTO settings (key, value) VALUES ('cloud_ai_enabled', 'true')"
            )
            connection.execute("PRAGMA user_version = 1")
            connection.commit()
            connection.close()

            migrated = open_database(database_path)
            try:
                version = migrated.execute("PRAGMA user_version").fetchone()[0]
                cloud_setting = migrated.execute(
                    "SELECT value FROM settings WHERE key = 'cloud_ai_enabled'"
                ).fetchone()[0]
                planner_tables = {
                    row[0]
                    for row in migrated.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    )
                }
            finally:
                migrated.close()

        self.assertEqual(version, SCHEMA_VERSION)
        self.assertEqual(cloud_setting, "false")
        self.assertTrue(
            {
                "daily_plans",
                "tasks",
                "monitoring_sessions",
                "activity_events",
                "browser_events",
            }.issubset(planner_tables)
        )

    def test_phase_two_database_migrates_and_preserves_planned_tasks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "guardian.sqlite3"
            connection = sqlite3.connect(database_path)
            connection.executescript(
                """
                CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE daily_plans (id INTEGER PRIMARY KEY, plan_date TEXT NOT NULL UNIQUE);
                CREATE TABLE tasks (
                    id INTEGER PRIMARY KEY,
                    plan_id INTEGER NOT NULL REFERENCES daily_plans(id) ON DELETE CASCADE,
                    title TEXT NOT NULL,
                    planned_minutes INTEGER NOT NULL,
                    position INTEGER NOT NULL,
                    is_complete INTEGER NOT NULL DEFAULT 0,
                    is_current INTEGER NOT NULL DEFAULT 0,
                    UNIQUE (plan_id, position)
                );
                INSERT INTO daily_plans (id, plan_date) VALUES (1, '2026-12-07');
                INSERT INTO tasks (id, plan_id, title, planned_minutes, position)
                VALUES (1, 1, 'Existing plan task', 90, 0);
                PRAGMA user_version = 2;
                """
            )
            connection.close()

            migrated = open_database(database_path)
            try:
                version = migrated.execute("PRAGMA user_version").fetchone()[0]
                task_title = migrated.execute(
                    "SELECT title FROM tasks WHERE id = 1"
                ).fetchone()[0]
                activity_table = migrated.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' "
                    "AND name = 'activity_events'"
                ).fetchone()
            finally:
                migrated.close()

        self.assertEqual(version, SCHEMA_VERSION)
        self.assertEqual(task_title, "Existing plan task")
        self.assertIsNotNone(activity_table)

    def test_database_path_uses_windows_local_app_data(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"LOCALAPPDATA": directory}):
                self.assertEqual(
                    get_database_path(),
                    Path(directory) / "Guardian" / "guardian.sqlite3",
                )


if __name__ == "__main__":
    unittest.main()
