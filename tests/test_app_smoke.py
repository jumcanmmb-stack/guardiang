"""An offscreen smoke test for the PySide6 desktop shell."""

from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PYSIDE_AVAILABLE = importlib.util.find_spec("PySide6") is not None


class NoWindowDetector:
    def detect(self):
        return None


@unittest.skipUnless(PYSIDE_AVAILABLE, "PySide6 is required for the desktop smoke test")
class MainWindowSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from PySide6.QtWidgets import QApplication

        from guardian.monitoring.repository import MonitoringRepository
        from guardian.monitoring.service import MonitoringService
        from guardian.planner.repository import PlannerRepository
        from guardian.settings.repository import SettingsRepository
        from guardian.ui.main_window import MainWindow

        cls._application = QApplication.instance() or QApplication([])
        cls._temporary_directory = tempfile.TemporaryDirectory()
        database_path = Path(cls._temporary_directory.name) / "guardian.sqlite3"
        planner_repository = PlannerRepository(database_path)
        planner_repository.add_task(date.today(), "Sample planner task", 75)
        monitoring_service = MonitoringService(
            MonitoringRepository(database_path), NoWindowDetector()
        )
        cls._window = MainWindow(
            SettingsRepository(database_path),
            planner_repository,
            monitoring_service,
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls._window.close()
        cls._temporary_directory.cleanup()

    def test_window_opens_with_monitoring_off(self) -> None:
        from PySide6.QtWidgets import QLabel

        self.assertEqual(self._window.windowTitle(), "Guardian")
        self.assertFalse(self._window.windowIcon().isNull())
        self.assertEqual(self._window.pages.count(), 4)
        self.assertEqual(self._window.daily_planner_page.task_table.rowCount(), 1)
        self.assertEqual(
            self._window.daily_planner_page.task_table.item(0, 0).text(),
            "Sample planner task",
        )
        self.assertTrue(self._window.monitoring_page.start_button.isEnabled())
        self.assertFalse(self._window.monitoring_page.pause_button.isEnabled())
        self.assertEqual(
            self._window.dashboard_page.findChild(
                QLabel, "monitoringStatus"
            ).text(),
            "Monitoring is off",
        )

    def test_menu_toggles_navigation_and_keeps_selected_page(self) -> None:
        self.assertTrue(self._window.navigation.isHidden())
        self._window.menu_button.click()
        self.assertFalse(self._window.navigation.isHidden())
        self._window.nav_buttons["monitoring"].click()
        self.assertEqual(self._window.pages.currentIndex(), 2)
        self.assertEqual(self._window.page_title.text(), "Monitoring")
        self._window.menu_button.click()
        self.assertTrue(self._window.navigation.isHidden())
        self.assertEqual(self._window.pages.currentIndex(), 2)

    def test_progress_appears_in_menu(self) -> None:
        self._window.menu_button.setChecked(True)
        self.assertFalse(self._window.goal_card.isHidden())
        self.assertEqual(self._window.goal_summary.text(), "0 of 1 tasks complete")
        task = self._window._planner_repository.get_plan(date.today()).tasks[0]
        self._window.daily_planner_page._toggle_complete(task)
        self.assertEqual(self._window.goal_summary.text(), "1 of 1 tasks complete")
        self._window.daily_planner_page._toggle_complete(
            self._window._planner_repository.get_plan(date.today()).tasks[0]
        )
        self._window.menu_button.setChecked(False)


if __name__ == "__main__":
    unittest.main()
