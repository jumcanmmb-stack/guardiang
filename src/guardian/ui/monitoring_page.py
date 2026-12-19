"""Opt-in foreground app monitoring controls and local activity timeline."""

from __future__ import annotations

import sqlite3
from datetime import date

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from guardian.monitoring.models import ActivityCategory, MonitoringState
from guardian.monitoring.service import MonitoringService
from guardian.browser.repository import BrowserRepository
from guardian.planner.repository import PlannerRepository


class MonitoringPage(QWidget):
    """Start, pause, resume, and end local foreground app monitoring."""

    state_changed = Signal(str)
    SAMPLE_INTERVAL_MS = 5_000

    def __init__(
        self,
        service: MonitoringService,
        planner_repository: PlannerRepository,
        browser_repository: BrowserRepository | None = None,
    ) -> None:
        super().__init__()
        self._service = service
        self._planner_repository = planner_repository
        self._browser_repository = browser_repository

        layout = QVBoxLayout(self)
        heading = QLabel("Monitoring")
        heading.setObjectName("pageTitle")
        layout.addWidget(heading)

        privacy_note = QLabel(
            "Monitoring runs only after you start it. Guardian records app names and "
            "time locally. The optional browser companion records only website hostnames "
            "while monitoring is active. Guardian does not read window titles, keystrokes, "
            "screenshots, page contents, or private messages."
        )
        privacy_note.setWordWrap(True)
        layout.addWidget(privacy_note)

        self.current_task_label = QLabel()
        self.current_task_label.setWordWrap(True)
        layout.addWidget(self.current_task_label)

        self.active_app_label = QLabel("Active app: Monitoring is off")
        self.active_app_label.setObjectName("activeAppStatus")
        layout.addWidget(self.active_app_label)

        controls = QHBoxLayout()
        self.start_button = QPushButton("Start Monitoring")
        self.pause_button = QPushButton("Pause Monitoring")
        self.resume_button = QPushButton("Resume Monitoring")
        self.end_button = QPushButton("End Session")
        self.clear_history_button = QPushButton("Clear Activity History")
        self.start_button.setAccessibleName("Start activity monitoring")
        self.pause_button.setAccessibleName("Pause activity monitoring")
        self.resume_button.setAccessibleName("Resume activity monitoring")
        self.end_button.setAccessibleName("End the monitoring session")
        for button in (
            self.start_button,
            self.pause_button,
            self.resume_button,
            self.end_button,
            self.clear_history_button,
        ):
            controls.addWidget(button)
        layout.addLayout(controls)

        self.status_label = QLabel("Monitoring is off.")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.empty_label = QLabel("No activity has been recorded yet.")
        layout.addWidget(self.empty_label)

        self.activity_table = QTableWidget(0, 4)
        self.activity_table.setHorizontalHeaderLabels(
            ["Started", "Application", "Category", "Duration"]
        )
        self.activity_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.activity_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.activity_table.setAlternatingRowColors(True)
        self.activity_table.verticalHeader().setVisible(False)
        header = self.activity_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.browser_empty_label = QLabel("No website activity has been recorded yet.")
        self.browser_table = QTableWidget(0, 4)
        self.browser_table.setHorizontalHeaderLabels(
            ["Started", "Website host", "Category", "Duration"]
        )
        self.browser_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.browser_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.browser_table.setAlternatingRowColors(True)
        self.browser_table.verticalHeader().setVisible(False)
        browser_header = self.browser_table.horizontalHeader()
        browser_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        browser_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        browser_header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        browser_header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)

        self.activity_tabs = QTabWidget()
        apps_tab = QWidget()
        apps_layout = QVBoxLayout(apps_tab)
        apps_layout.setContentsMargins(0, 7, 0, 0)
        apps_layout.addWidget(self.empty_label)
        apps_layout.addWidget(self.activity_table, 1)
        websites_tab = QWidget()
        websites_layout = QVBoxLayout(websites_tab)
        websites_layout.setContentsMargins(0, 7, 0, 0)
        websites_layout.addWidget(self.browser_empty_label)
        websites_layout.addWidget(self.browser_table, 1)
        self.activity_tabs.addTab(apps_tab, "Applications")
        self.activity_tabs.addTab(websites_tab, "Websites")
        layout.addWidget(self.activity_tabs, 1)
        self.review_button = QPushButton("Review selected category")
        self.review_button.clicked.connect(self._review_category)
        layout.addWidget(self.review_button)

        self._timer = QTimer(self)
        self._timer.setInterval(self.SAMPLE_INTERVAL_MS)
        self._timer.timeout.connect(self._sample)
        self.start_button.clicked.connect(self._start_monitoring)
        self.pause_button.clicked.connect(self._pause_monitoring)
        self.resume_button.clicked.connect(self._resume_monitoring)
        self.end_button.clicked.connect(self._end_monitoring)
        self.clear_history_button.clicked.connect(self._confirm_clear_history)

        self.refresh_task_context()
        self.refresh_activity()
        self._update_controls()

    def refresh_task_context(self) -> None:
        try:
            current_task = self._planner_repository.get_plan(date.today()).current_task
        except (OSError, RuntimeError, sqlite3.Error, TypeError, ValueError):
            self.current_task_label.setText("Current planned task: unavailable")
            return

        if current_task is None:
            self.current_task_label.setText("Current planned task: none selected")
        else:
            self.current_task_label.setText(
                f"Current planned task: {current_task.title}"
            )

    def refresh_activity(self) -> None:
        self._refresh_timeline()
        self._refresh_browser_timeline()

    def shutdown(self) -> None:
        """Stop timers and close the session before the app exits."""
        self._timer.stop()
        try:
            self._service.shutdown()
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            self.status_label.setText(
                "The session could not be closed cleanly. It will be closed on next launch."
            )
        self._update_controls()

    def _start_monitoring(self) -> None:
        try:
            self._service.start()
            self._timer.start()
            self.status_label.setText("Monitoring started. Pause or end the session at any time.")
            self._update_controls()
            self._sample()
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            self._pause_after_error()

    def _pause_monitoring(self) -> None:
        self._timer.stop()
        try:
            self._service.pause()
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            self.status_label.setText("Could not pause monitoring. Please end the session.")
        else:
            self.status_label.setText("Monitoring is paused. No activity is being sampled.")
        self._update_controls()
        self.refresh_activity()

    def _resume_monitoring(self) -> None:
        try:
            self._service.resume()
            self._timer.start()
            self.status_label.setText("Monitoring resumed.")
            self._update_controls()
            self._sample()
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            self.status_label.setText("Could not resume monitoring. Please end the session.")
            self._update_controls()

    def _end_monitoring(self) -> None:
        self._timer.stop()
        try:
            self._service.end()
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            self.status_label.setText("Could not end monitoring cleanly. Please try again.")
        else:
            self.active_app_label.setText("Active app: Monitoring is off")
            self.status_label.setText("Monitoring session ended.")
        self._update_controls()
        self.refresh_activity()

    def _sample(self) -> None:
        try:
            app_name = self._service.sample()
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            self._pause_after_error()
            return

        if app_name is None:
            self.active_app_label.setText("Active app: No foreground app to record")
        else:
            self.active_app_label.setText(f"Active app: {app_name}")
        self.refresh_task_context()
        self.refresh_activity()

    def _pause_after_error(self) -> None:
        self._timer.stop()
        try:
            if self._service.state is MonitoringState.ACTIVE:
                self._service.pause()
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            pass
        self.active_app_label.setText("Active app: Unavailable")
        self.status_label.setText(
            "Monitoring was paused because the foreground app could not be read or saved."
        )
        self._update_controls()
        self.refresh_activity()

    def _confirm_clear_history(self) -> None:
        answer = QMessageBox.question(
            self,
            "Clear activity history",
            "Delete recorded app names, website hosts, categories, and durations? "
            "Plans and settings will remain.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self._service.clear_history()
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            self.status_label.setText("Could not clear activity history. Please try again.")
        else:
            self.status_label.setText("Activity history was cleared from this computer.")
        self.refresh_activity()

    def _refresh_timeline(self) -> None:
        try:
            events = self._service.recent_activity()
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            self.activity_table.setRowCount(0)
            self.empty_label.setText("Activity history could not be loaded.")
            self.empty_label.setVisible(True)
            return

        self.activity_table.setRowCount(len(events))
        self.empty_label.setVisible(not events)
        self.empty_label.setText("No activity has been recorded yet.")
        for row, event in enumerate(events):
            started = event.started_at_utc.astimezone().strftime("%d %b %Y, %H:%M:%S")
            item = QTableWidgetItem(started)
            item.setData(Qt.ItemDataRole.UserRole, event.id)
            self.activity_table.setItem(row, 0, item)
            self.activity_table.setItem(row, 1, QTableWidgetItem(event.app_name))
            self.activity_table.setItem(row, 2, QTableWidgetItem(event.category.value))
            self.activity_table.setItem(
                row, 3, QTableWidgetItem(_format_duration(event.duration_seconds))
            )

    def _refresh_browser_timeline(self) -> None:
        if self._browser_repository is None:
            self.browser_table.setRowCount(0)
            self.browser_empty_label.setText(
                "The browser companion is not connected in this session."
            )
            self.browser_empty_label.setVisible(True)
            return
        try:
            events = self._browser_repository.recent_activity()
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            self.browser_table.setRowCount(0)
            self.browser_empty_label.setText("Website activity could not be loaded.")
            self.browser_empty_label.setVisible(True)
            return

        self.browser_table.setRowCount(len(events))
        self.browser_empty_label.setText("No website activity has been recorded yet.")
        self.browser_empty_label.setVisible(not events)
        for row, event in enumerate(events):
            started = event.started_at_utc.astimezone().strftime("%d %b %Y, %H:%M:%S")
            item = QTableWidgetItem(started)
            item.setData(Qt.ItemDataRole.UserRole, event.id)
            self.browser_table.setItem(row, 0, item)
            self.browser_table.setItem(row, 1, QTableWidgetItem(event.host))
            self.browser_table.setItem(row, 2, QTableWidgetItem(event.category.value))
            self.browser_table.setItem(
                row, 3, QTableWidgetItem(_format_duration(event.duration_seconds))
            )

    def _review_category(self) -> None:
        website = self.activity_tabs.currentIndex() == 1
        table = self.browser_table if website else self.activity_table
        row = table.currentRow()
        if row < 0 or table.item(row, 0) is None:
            self.status_label.setText("Select an activity row to review its category.")
            return
        event_id = table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        categories = [category.value for category in ActivityCategory]
        current = table.item(row, 2).text()
        choice, accepted = QInputDialog.getItem(
            self, "Review activity", "Category", categories,
            categories.index(current) if current in categories else 1, False,
        )
        if not accepted:
            return
        try:
            if website:
                if self._browser_repository is None:
                    return
                self._browser_repository.set_category(event_id, ActivityCategory(choice))
            else:
                self._service.set_category(event_id, ActivityCategory(choice))
        except (OSError, RuntimeError, sqlite3.Error, TypeError, ValueError):
            self.status_label.setText("Could not save the category.")
        else:
            self.status_label.setText("Activity category saved.")
        self.refresh_activity()

    def _update_controls(self) -> None:
        state = self._service.state
        self.start_button.setEnabled(state is MonitoringState.STOPPED)
        self.pause_button.setEnabled(state is MonitoringState.ACTIVE)
        self.resume_button.setEnabled(state is MonitoringState.PAUSED)
        self.end_button.setEnabled(state is not MonitoringState.STOPPED)
        self.clear_history_button.setEnabled(state is MonitoringState.STOPPED)

        if state is MonitoringState.STOPPED:
            self.active_app_label.setText("Active app: Monitoring is off")
        elif state is MonitoringState.PAUSED:
            self.active_app_label.setText("Active app: Monitoring is paused")

        self.state_changed.emit(state.value)


def _format_duration(seconds: int) -> str:
    hours, remaining = divmod(seconds, 3600)
    minutes, seconds = divmod(remaining, 60)
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m {seconds}s"
    return f"{seconds}s"
