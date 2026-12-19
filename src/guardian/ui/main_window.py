"""Main desktop shell and navigation for the Guardian dashboard."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from guardian.browser.activity import BrowserActivityService
from guardian.browser.bridge import LocalBrowserBridge
from guardian.browser.repository import BrowserRepository
from guardian.monitoring.models import MonitoringState
from guardian.monitoring.service import MonitoringService
from guardian.planner.repository import PlannerRepository
from guardian.settings.repository import SettingsRepository
from guardian.ui.daily_planner_page import DailyPlannerPage
from guardian.ui.dashboard_page import DashboardPage
from guardian.ui.monitoring_page import MonitoringPage
from guardian.ui.settings_page import SettingsPage
from guardian.ui.theme import GUARDIAN_THEME


class MainWindow(QMainWindow):
    """Guardian navigation shell with an opt-in local activity dashboard."""

    def __init__(
        self,
        settings_repository: SettingsRepository,
        planner_repository: PlannerRepository,
        monitoring_service: MonitoringService,
        browser_repository: BrowserRepository | None = None,
        browser_activity: BrowserActivityService | None = None,
        browser_bridge: LocalBrowserBridge | None = None,
    ) -> None:
        super().__init__()
        self._planner_repository = planner_repository
        self._monitoring_service = monitoring_service
        self._browser_bridge = browser_bridge
        self.setWindowTitle("Guardian")
        icon_path = Path(__file__).parents[1] / "assets" / "guardian.ico"
        self.setWindowIcon(QIcon(str(icon_path)))
        self.resize(1440, 930)
        self.setMinimumSize(1120, 760)
        self.setStyleSheet(GUARDIAN_THEME)

        container = QWidget()
        container.setObjectName("appShell")
        root_layout = QVBoxLayout(container)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        self.setCentralWidget(container)

        top_bar = QWidget()
        top_bar.setObjectName("topBar")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(16, 8, 16, 8)
        top_layout.setSpacing(12)
        self.menu_button = QPushButton()
        self.menu_button.setObjectName("menuButton")
        self.menu_button.setIcon(_menu_icon())
        self.menu_button.setIconSize(QSize(24, 24))
        self.menu_button.setCheckable(True)
        self.menu_button.setAccessibleName("Open navigation menu")
        self.menu_button.setToolTip("Open navigation menu")
        self.menu_button.setFixedSize(42, 38)
        top_layout.addWidget(self.menu_button)
        self.page_title = QLabel("Dashboard")
        self.page_title.setObjectName("topBarTitle")
        top_layout.addWidget(self.page_title)
        top_layout.addStretch(1)
        root_layout.addWidget(top_bar)

        body = QWidget()
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)
        root_layout.addWidget(body, 1)

        self.navigation = QWidget()
        self.navigation.setObjectName("navigation")
        self.navigation.setFixedWidth(218)
        navigation_layout = QVBoxLayout(self.navigation)
        navigation_layout.setContentsMargins(15, 20, 15, 18)
        navigation_layout.setSpacing(8)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        brand_mark = QLabel()
        brand_mark.setObjectName("brandMark")
        brand_mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_mark.setFixedSize(48, 48)
        brand_mark.setPixmap(QIcon(str(icon_path)).pixmap(38, 38))
        brand_text = QVBoxLayout()
        brand_title = QLabel("Personal AI\nGuardian")
        brand_title.setObjectName("brandTitle")
        brand_tagline = QLabel("Focus Today. Achieve More.")
        brand_tagline.setObjectName("brandTagline")
        brand_tagline.setWordWrap(True)
        brand_text.addWidget(brand_title)
        brand_text.addWidget(brand_tagline)
        brand_row.addWidget(brand_mark)
        brand_row.addLayout(brand_text, 1)
        navigation_layout.addLayout(brand_row)
        navigation_layout.addSpacing(18)

        self.nav_buttons: dict[str, QPushButton] = {}
        nav_items = (
            ("dashboard", "⌂   Dashboard"),
            ("planner", "▦   Daily Planner"),
            ("monitoring", "◷   Monitoring"),
            ("settings", "⚙   Settings"),
        )
        for page_key, text in nav_items:
            button = QPushButton(text)
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setAccessibleName(f"Open {page_key.replace('_', ' ')}")
            button.clicked.connect(lambda _checked=False, key=page_key: self._navigate(key))
            navigation_layout.addWidget(button)
            self.nav_buttons[page_key] = button
        navigation_layout.addStretch(1)

        self.goal_card = QFrame()
        self.goal_card.setObjectName("card")
        goal_layout = QVBoxLayout(self.goal_card)
        goal_layout.setContentsMargins(12, 12, 12, 12)
        goal_title = QLabel("Today's Progress")
        goal_title.setObjectName("cardTitle")
        self.goal_summary = QLabel()
        self.goal_summary.setObjectName("muted")
        self.goal_summary.setWordWrap(True)
        self.goal_progress = QProgressBar()
        self.goal_progress.setTextVisible(False)
        goal_layout.addWidget(goal_title)
        goal_layout.addWidget(self.goal_summary)
        goal_layout.addWidget(self.goal_progress)
        navigation_layout.addWidget(self.goal_card)

        footer_note = QLabel("Activity is stored on this computer.")
        footer_note.setObjectName("muted")
        footer_note.setWordWrap(True)
        footer_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        navigation_layout.addWidget(footer_note)
        body_layout.addWidget(self.navigation)
        self.navigation.hide()
        self.menu_button.toggled.connect(self._toggle_navigation)

        self.pages = QStackedWidget()
        self.pages.setObjectName("pageCanvas")
        self.dashboard_page = DashboardPage(
            planner_repository,
            monitoring_service,
            browser_repository,
            browser_activity,
        )
        self.daily_planner_page = DailyPlannerPage(planner_repository)
        self.monitoring_page = MonitoringPage(
            monitoring_service,
            planner_repository,
            browser_repository=browser_repository,
        )
        self.settings_page = SettingsPage(
            settings_repository,
            browser_bridge=browser_bridge,
            browser_activity=browser_activity,
        )
        for page in (
            self.dashboard_page,
            self.daily_planner_page,
            self.monitoring_page,
            self.settings_page,
        ):
            self.pages.addWidget(page)
        body_layout.addWidget(self.pages, 1)

        self.dashboard_page.navigation_requested.connect(self._navigate)
        self.daily_planner_page.plan_changed.connect(self._update_goal_progress)
        self.monitoring_page.state_changed.connect(self._on_monitoring_state_changed)
        self.pages.currentChanged.connect(self._refresh_page_context)
        self._navigate("dashboard")
        self._update_goal_progress()

    def _toggle_navigation(self, visible: bool) -> None:
        self.navigation.setVisible(visible)
        if visible:
            self._update_goal_progress()
        description = "Close navigation menu" if visible else "Open navigation menu"
        self.menu_button.setAccessibleName(description)
        self.menu_button.setToolTip(description)

    def _update_goal_progress(self) -> None:
        try:
            plan = self._planner_repository.get_plan(date.today())
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            self.goal_summary.setText("Today's plan is unavailable")
            self.goal_progress.setRange(0, 1)
            self.goal_progress.setValue(0)
            return
        total = len(plan.tasks)
        self.goal_summary.setText(
            f"{plan.completed_count} of {total} tasks complete" if total else "No tasks planned yet"
        )
        self.goal_progress.setRange(0, max(1, total))
        self.goal_progress.setValue(plan.completed_count)

    def _navigate(self, page_key: str) -> None:
        page_indexes = {"dashboard": 0, "planner": 1, "monitoring": 2, "settings": 3}
        if page_key not in page_indexes:
            return
        self.pages.setCurrentIndex(page_indexes[page_key])
        self.page_title.setText({
            "dashboard": "Dashboard", "planner": "Daily Planner",
            "monitoring": "Monitoring", "settings": "Settings",
        }[page_key])
        for key, button in self.nav_buttons.items():
            button.setChecked(key == page_key)

    def _on_monitoring_state_changed(self, _state: str) -> None:
        self.dashboard_page.refresh()
        if self.pages.currentIndex() == 3:
            self.settings_page.refresh_bridge_status()

    def _refresh_page_context(self, page_index: int) -> None:
        if page_index == 0:
            self.dashboard_page.refresh()
        elif page_index == 2:
            self.monitoring_page.refresh_task_context()
            self.monitoring_page.refresh_activity()
        elif page_index == 3:
            self.settings_page.refresh_bridge_status()

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt event name
        self.monitoring_page.shutdown()
        if self._browser_bridge is not None:
            self._browser_bridge.stop()
        super().closeEvent(event)


def _menu_icon() -> QIcon:
    """Draw three clear bars at the menu button's icon size."""
    image = QPixmap(24, 24)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor("#dceaff"), 2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    for y in (6, 12, 18):
        painter.drawLine(3, y, 21, y)
    painter.end()
    return QIcon(image)
