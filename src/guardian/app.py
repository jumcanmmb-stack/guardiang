"""Application startup."""

from __future__ import annotations

import sys
import ctypes
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from guardian.browser.activity import BrowserActivityService
from guardian.browser.bridge import LocalBrowserBridge
from guardian.browser.repository import BrowserRepository
from guardian.classification.service import ActivityClassificationService
from guardian.monitoring.detector import ForegroundWindowDetector
from guardian.monitoring.repository import MonitoringRepository
from guardian.monitoring.service import MonitoringService
from guardian.paths import get_database_path
from guardian.planner.repository import PlannerRepository
from guardian.settings.repository import SettingsRepository
from guardian.ui.main_window import MainWindow


def run() -> int:
    """Start the Guardian desktop application."""
    _set_windows_app_identity()
    application = QApplication.instance() or QApplication(sys.argv)
    application.setApplicationName("Guardian")
    application.setWindowIcon(
        QIcon(str(Path(__file__).parent / "assets" / "guardian.ico"))
    )

    database_path = get_database_path()
    settings_repository = SettingsRepository(database_path)
    planner_repository = PlannerRepository(database_path)
    monitoring_repository = MonitoringRepository(database_path)
    browser_repository = BrowserRepository(database_path)
    classifier = ActivityClassificationService(
        settings_repository, planner_repository, monitoring_repository, browser_repository
    )
    monitoring_service = MonitoringService(
        monitoring_repository,
        ForegroundWindowDetector(),
        classifier=classifier,
    )
    monitoring_service.add_state_listener(classifier.on_monitoring_state)
    browser_activity = BrowserActivityService(
        browser_repository, monitoring_service, classifier=classifier
    )
    browser_bridge = LocalBrowserBridge(
        monitoring_service,
        browser_activity,
        settings_repository.get_or_create_browser_token(),
    )
    browser_bridge.start()
    window = MainWindow(
        settings_repository,
        planner_repository,
        monitoring_service,
        browser_repository=browser_repository,
        browser_activity=browser_activity,
        browser_bridge=browser_bridge,
    )
    application.aboutToQuit.connect(browser_bridge.stop)
    application.aboutToQuit.connect(classifier.close)
    application.setQuitOnLastWindowClosed(True)
    window.show()
    window.raise_()
    window.activateWindow()
    return application.exec()


def _set_windows_app_identity() -> None:
    """Give Guardian its own Windows taskbar group and window icon."""
    if sys.platform != "win32":
        return
    try:
        set_app_id = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        set_app_id.argtypes = [ctypes.c_wchar_p]
        set_app_id.restype = ctypes.c_long
        set_app_id("PersonalAIGuardian.Desktop")
    except (AttributeError, OSError):
        pass
