"""Tests for opt-in monitoring state and local activity storage."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from guardian.database.connection import open_database
from guardian.monitoring.models import DetectedWindow, MonitoringState
from guardian.monitoring.repository import MonitoringRepository
from guardian.monitoring.service import MonitoringService


class FakeClock:
    def __init__(self) -> None:
        self.monotonic_seconds = 0.0
        self.utc_time = datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc)

    def monotonic(self) -> float:
        return self.monotonic_seconds

    def now(self) -> datetime:
        return self.utc_time

    def advance(self, seconds: int) -> None:
        self.monotonic_seconds += seconds
        self.utc_time += timedelta(seconds=seconds)


class FakeDetector:
    def __init__(self) -> None:
        self.current: DetectedWindow | None = None
        self.calls = 0

    def detect(self) -> DetectedWindow | None:
        self.calls += 1
        return self.current


class MonitoringTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self._temporary_directory.name) / "guardian.sqlite3"
        self.repository = MonitoringRepository(self.database_path)
        self.clock = FakeClock()
        self.detector = FakeDetector()
        self.service = MonitoringService(
            self.repository,
            self.detector,
            monotonic_clock=self.clock.monotonic,
            utc_clock=self.clock.now,
        )

    def tearDown(self) -> None:
        self._temporary_directory.cleanup()

    def test_monitoring_records_only_after_start_and_stops_during_pause(self) -> None:
        self.detector.current = DetectedWindow(10, 101, "Code")
        self.assertIsNone(self.service.sample())
        self.assertEqual(self.detector.calls, 0)
        self.assertEqual(self.repository.recent_activity(), ())

        self.service.start()
        self.assertEqual(self.service.state, MonitoringState.ACTIVE)
        self.assertEqual(self.service.sample(), "Code")
        self.clock.advance(5)
        self.service.sample()
        self.service.pause()

        self.detector.current = DetectedWindow(20, 202, "Game")
        self.clock.advance(30)
        self.assertIsNone(self.service.sample())
        self.assertEqual(self.detector.calls, 2)

        first_event = self.repository.recent_activity()[0]
        self.assertEqual(first_event.app_name, "Code")
        self.assertEqual(first_event.duration_seconds, 5)
        self.assertEqual(first_event.category.value, "Needs checking")

        self.service.resume()
        self.service.sample()
        self.clock.advance(3)
        self.service.end()

        events = self.repository.recent_activity()
        self.assertEqual([event.app_name for event in events], ["Game", "Code"])
        self.assertEqual(events[0].duration_seconds, 3)
        self.assertEqual(self.service.state, MonitoringState.STOPPED)

    def test_stored_events_omit_window_titles_and_process_identifiers(self) -> None:
        self.service.start()
        self.detector.current = DetectedWindow(1234, 5678, "Browser")
        self.service.sample()

        connection = open_database(self.database_path)
        try:
            columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(activity_events)")
            }
        finally:
            connection.close()

        self.assertIn("app_name", columns)
        self.assertNotIn("window_title", columns)
        self.assertNotIn("window_handle", columns)
        self.assertNotIn("process_id", columns)
        self.assertNotIn("executable_path", columns)

    def test_abandoned_session_closes_at_last_recorded_sample(self) -> None:
        session_id = self.repository.start_session(self.clock.now())
        event_id = self.repository.start_activity_event(
            session_id, "Editor", self.clock.now()
        )
        self.clock.advance(5)
        last_recorded_sample = self.clock.now()
        self.repository.update_activity_event(event_id, last_recorded_sample, 5)

        MonitoringService(
            self.repository,
            self.detector,
            monotonic_clock=self.clock.monotonic,
            utc_clock=self.clock.now,
        )

        connection = open_database(self.database_path)
        try:
            session = connection.execute(
                "SELECT state, ended_at_utc FROM monitoring_sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
        finally:
            connection.close()
        self.assertEqual(session["state"], "ended")
        self.assertEqual(
            session["ended_at_utc"],
            last_recorded_sample.isoformat(timespec="seconds"),
        )

    def test_history_cannot_be_cleared_until_session_ends(self) -> None:
        self.service.start()
        with self.assertRaises(RuntimeError):
            self.service.clear_history()

        self.service.end()
        self.service.clear_history()
        self.assertEqual(self.repository.recent_activity(), ())


if __name__ == "__main__":
    unittest.main()
