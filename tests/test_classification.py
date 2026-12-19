"""Local tests for task context and activity categories."""

import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from guardian.browser.repository import BrowserRepository
from guardian.classification.service import ActivityClassificationService
from guardian.monitoring.models import ActivityCategory, MonitoringState
from guardian.monitoring.repository import MonitoringRepository
from guardian.monitoring.summary import category_seconds
from guardian.planner.repository import PlannerRepository
from guardian.settings.repository import SettingsRepository


class ClassificationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        path = Path(self.directory.name) / "guardian.sqlite3"
        self.settings = SettingsRepository(path)
        self.planner = PlannerRepository(path)
        self.apps = MonitoringRepository(path)
        self.sites = BrowserRepository(path)
        self.start = datetime(2026, 12, 7, 9, tzinfo=timezone.utc)
        self.task = self.planner.add_task(date.today(), "Python study", 60)
        self.session = self.apps.start_session(self.start)

    def tearDown(self):
        self.directory.cleanup()

    def test_review_is_preserved_when_automatic_result_arrives(self):
        event = self.apps.start_activity_event(self.session, "Code", self.start, task_id=self.task)
        self.apps.set_category(event, ActivityCategory.PRODUCTIVE)
        self.apps.set_category(event, ActivityCategory.LIKELY_DISTRACTION, automatic_at=self.start)
        saved = self.apps.recent_activity()[0]
        self.assertEqual(saved.category, ActivityCategory.PRODUCTIVE)
        self.assertEqual(saved.task_id, self.task)

    def test_cloud_is_opt_in_and_uses_current_task(self):
        self.planner.set_current_task(self.task)
        classifier = ActivityClassificationService(self.settings, self.planner, self.apps, self.sites)
        try:
            classifier.on_monitoring_state(MonitoringState.ACTIVE)
            event = self.apps.start_activity_event(self.session, "Code", self.start, task_id=self.task)
            with patch("guardian.classification.service.provider_configured", return_value=True), patch(
                "guardian.classification.service.classify_activity",
                return_value=ActivityCategory.PRODUCTIVE,
            ) as classify:
                classifier.submit("app", event, self.start, "Code", classifier.current_task())
                classifier._executor.submit(lambda: None).result(timeout=3)
                classify.assert_not_called()
                self.settings.set_setting("cloud_ai_enabled", True)
                classifier.submit("app", event, self.start, "Code", classifier.current_task())
                classifier._executor.submit(lambda: None).result(timeout=3)
                classify.assert_called_once()
            self.assertEqual(self.apps.recent_activity()[0].category, ActivityCategory.PRODUCTIVE)
        finally:
            classifier.close()

    def test_browser_time_replaces_foreground_browser_time(self):
        app = self.apps.start_activity_event(self.session, "chrome", self.start)
        self.apps.update_activity_event(app, self.start + timedelta(seconds=60), 60)
        site = self.sites.start_event(self.session, "docs.python.org", self.start + timedelta(seconds=10))
        self.sites.update_event(site, self.start + timedelta(seconds=40), 30)
        self.sites.set_category(site, ActivityCategory.PRODUCTIVE)
        totals = category_seconds(
            self.apps.recent_activity(), self.sites.recent_activity(),
            self.start, self.start + timedelta(minutes=1),
        )
        self.assertEqual(totals[ActivityCategory.PRODUCTIVE], 30)
        self.assertEqual(totals[ActivityCategory.NEEDS_CHECKING], 30)
        self.assertEqual(sum(totals.values()), 60)
