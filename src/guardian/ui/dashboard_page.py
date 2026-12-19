"""Data-backed dashboard cards styled after the Guardian reference image."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, time, timedelta

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from guardian.browser.activity import BrowserActivityService
from guardian.browser.repository import BrowserRepository
from guardian.monitoring.models import ActivityCategory, MonitoringState
from guardian.monitoring.service import MonitoringService
from guardian.monitoring.summary import category_seconds
from guardian.planner.models import DailyPlan
from guardian.planner.repository import PlannerRepository
from guardian.ui.mascot import GuardianMascot
from guardian.ui.productivity_chart import CATEGORY_COLORS, ProductivityChart


class DashboardPage(QWidget):
    navigation_requested = Signal(str)

    def __init__(
        self,
        planner_repository: PlannerRepository,
        monitoring_service: MonitoringService,
        browser_repository: BrowserRepository | None = None,
        browser_activity: BrowserActivityService | None = None,
    ) -> None:
        super().__init__()
        self._planner_repository = planner_repository
        self._monitoring_service = monitoring_service
        self._browser_repository = browser_repository
        self._browser_activity = browser_activity
        self._today_plan = DailyPlan(date.today())
        self._set_root_layout()
        self._build_hero()
        self._build_cards()
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(30_000)
        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self.refresh)
        self._refresh_timer.start(5_000)
        self.refresh()

    def _set_root_layout(self) -> None:
        self.setObjectName("pageCanvas")
        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(23, 20, 23, 22)
        self._root.setSpacing(16)

    def _build_hero(self) -> None:
        self.hero = QFrame()
        self.hero.setObjectName("heroCard")
        row = QHBoxLayout(self.hero)
        row.setContentsMargins(18, 13, 18, 13)
        row.setSpacing(16)
        row.addWidget(GuardianMascot())

        message_column = QVBoxLayout()
        self.greeting_label = QLabel()
        self.greeting_label.setObjectName("heroTitle")
        self.greeting_subtitle = QLabel("Plan a focused day, one task at a time.")
        self.greeting_subtitle.setObjectName("heroSubtitle")
        message_column.addStretch(1)
        message_column.addWidget(self.greeting_label)
        message_column.addWidget(self.greeting_subtitle)
        message_column.addStretch(1)
        row.addLayout(message_column, 1)

        date_column = QVBoxLayout()
        self.date_label = QLabel()
        self.date_label.setObjectName("muted")
        self.clock_label = QLabel()
        self.clock_label.setObjectName("clockText")
        date_column.addStretch(1)
        date_column.addWidget(self.date_label)
        date_column.addWidget(self.clock_label)
        date_column.addStretch(1)
        row.addLayout(date_column)

        self.status_badge = QFrame()
        self.status_badge.setObjectName("statePill")
        self.status_badge.setMinimumWidth(175)
        badge_layout = QHBoxLayout(self.status_badge)
        badge_layout.setContentsMargins(10, 5, 10, 5)
        badge_layout.setSpacing(7)
        self.monitoring_dot = QLabel("●")
        self.monitoring_dot.setObjectName("monitoringDot")
        self.monitoring_pill = QLabel("Monitoring is off")
        self.monitoring_pill.setObjectName("monitoringStatus")
        self.monitoring_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge_layout.addWidget(self.monitoring_dot)
        badge_layout.addWidget(self.monitoring_pill)
        row.addWidget(self.status_badge)
        self._root.addWidget(self.hero)
        self._update_clock()

    def _build_cards(self) -> None:
        grid = QGridLayout()
        grid.setSpacing(15)
        self._root.addLayout(grid, 1)

        self.tasks_card, tasks_layout = _create_card("Today's Tasks")
        self.tasks_summary = QLabel()
        self.tasks_summary.setObjectName("muted")
        tasks_layout.addWidget(self.tasks_summary)
        self.task_list = QVBoxLayout()
        self.task_list.setSpacing(3)
        tasks_layout.addLayout(self.task_list, 1)
        self.tasks_progress = QProgressBar()
        self.tasks_progress.setTextVisible(False)
        tasks_layout.addWidget(self.tasks_progress)
        task_buttons = QHBoxLayout()
        self.add_task_button = QPushButton("＋  Add task")
        self.add_task_button.setObjectName("primaryButton")
        self.manage_tasks_button = QPushButton("☷  Manage tasks")
        self.add_task_button.clicked.connect(
            lambda: self.navigation_requested.emit("planner")
        )
        self.manage_tasks_button.clicked.connect(
            lambda: self.navigation_requested.emit("planner")
        )
        task_buttons.addWidget(self.add_task_button)
        task_buttons.addWidget(self.manage_tasks_button)
        tasks_layout.addLayout(task_buttons)

        self.activity_card, activity_layout = _create_card("Productivity Overview")
        activity_caption = QLabel("Recorded today during monitoring sessions")
        activity_caption.setObjectName("muted")
        activity_layout.addWidget(activity_caption)
        breakdown = QHBoxLayout()
        self.productivity_chart = ProductivityChart()
        breakdown.addWidget(self.productivity_chart)
        legend = QVBoxLayout()
        self.category_values = {}
        for category, color in CATEGORY_COLORS.items():
            row = QHBoxLayout()
            dot = QLabel("●")
            dot.setStyleSheet(f"color: {color};")
            row.addWidget(dot)
            row.addWidget(QLabel(category.value))
            row.addStretch(1)
            value = QLabel("0s")
            self.category_values[category] = value
            row.addWidget(value)
            legend.addLayout(row)
        breakdown.addLayout(legend, 1)
        activity_layout.addLayout(breakdown)
        self.activity_note = QLabel()
        self.activity_note.setObjectName("muted")
        self.activity_note.setWordWrap(True)
        activity_layout.addStretch(1)
        activity_layout.addWidget(self.activity_note)

        self.current_card, current_layout = _create_card("Current Focus")
        self.current_app_label = QLabel()
        self.current_app_label.setObjectName("cardTitle")
        self.current_app_label.setWordWrap(True)
        self.current_site_label = QLabel()
        self.current_site_label.setObjectName("muted")
        self.current_task_label = QLabel()
        self.current_task_label.setObjectName("muted")
        self.current_task_label.setWordWrap(True)
        current_layout.addWidget(self.current_app_label)
        current_layout.addWidget(self.current_site_label)
        current_layout.addSpacing(12)
        current_layout.addWidget(self.current_task_label)
        current_layout.addStretch(1)
        monitoring_button = QPushButton("Open monitoring controls")
        monitoring_button.clicked.connect(
            lambda: self.navigation_requested.emit("monitoring")
        )
        current_layout.addWidget(monitoring_button)

        self.recent_card, recent_layout = _create_card("Recent Activity")
        self.recent_note = QLabel()
        self.recent_note.setObjectName("muted")
        self.recent_note.setWordWrap(True)
        recent_layout.addWidget(self.recent_note)
        self.recent_list = QVBoxLayout()
        self.recent_list.setSpacing(7)
        recent_layout.addLayout(self.recent_list, 1)
        recent_button = QPushButton("View activity timeline")
        recent_button.clicked.connect(
            lambda: self.navigation_requested.emit("monitoring")
        )
        recent_layout.addWidget(recent_button)

        grid.addWidget(self.tasks_card, 0, 0)
        grid.addWidget(self.activity_card, 0, 1)
        grid.addWidget(self.current_card, 1, 0)
        grid.addWidget(self.recent_card, 1, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(0, 1)
        grid.setRowStretch(1, 1)

    def refresh(self) -> None:
        self._update_clock()
        try:
            self._today_plan = self._planner_repository.get_plan(date.today())
            app_events = self._monitoring_service.recent_activity(4)
            website_events = (
                self._browser_repository.recent_activity(4)
                if self._browser_repository is not None
                else ()
            )
            today = date.today()
            start = datetime.combine(today, time.min).astimezone()
            end = datetime.combine(today + timedelta(days=1), time.min).astimezone()
            daily_apps = self._monitoring_service.activity_between(start, end)
            daily_sites = (
                self._browser_repository.activity_between(start, end)
                if self._browser_repository is not None else ()
            )
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            self.tasks_summary.setText("Today's plan could not be loaded.")
            self.activity_note.setText("Activity totals are unavailable.")
            self._render_tasks(DailyPlan(date.today()))
            self._render_recent((), ())
            self._update_monitoring_state()
            return

        self._render_tasks(self._today_plan)
        totals = category_seconds(daily_apps, daily_sites, start, end)
        self.productivity_chart.set_seconds(totals)
        for category, seconds in totals.items():
            self.category_values[category].setText(_format_seconds(seconds))
        host_count = len({event.host for event in daily_sites})
        self.activity_note.setText(
            f"{len(daily_apps)} app events · {host_count} website hosts · "
            "website time is counted once while the browser is in front."
        )
        self._render_current_focus()
        self._render_recent(app_events, website_events)
        self._update_monitoring_state()

    def _render_tasks(self, plan: DailyPlan) -> None:
        _clear_layout(self.task_list)
        total = len(plan.tasks)
        self.tasks_summary.setText(
            f"{total} task{'s' if total != 1 else ''} · "
            f"{_format_minutes(plan.planned_minutes)} planned · "
            f"{plan.completed_count} complete"
        )
        self.tasks_progress.setMaximum(max(1, total))
        self.tasks_progress.setValue(plan.completed_count)
        for task in plan.tasks[:5]:
            row = QHBoxLayout()
            icon = QLabel("✓" if task.is_complete else ("◉" if task.is_current else "○"))
            icon.setStyleSheet(
                "color: #28ddb0; font-size: 14pt; font-weight: 700;"
                if task.is_complete or task.is_current
                else "color: #7386ac; font-size: 14pt;"
            )
            text_column = QVBoxLayout()
            title = QLabel(task.title)
            title.setWordWrap(True)
            subtitle = QLabel(
                "Completed" if task.is_complete else (
                    "Current task" if task.is_current else "Planned"
                )
            )
            subtitle.setObjectName("muted")
            text_column.addWidget(title)
            text_column.addWidget(subtitle)
            time = QLabel(_format_minutes(task.planned_minutes))
            time.setObjectName("muted")
            row.addWidget(icon)
            row.addLayout(text_column, 1)
            row.addWidget(time)
            widget = QWidget()
            widget.setLayout(row)
            self.task_list.addWidget(widget)
        if not plan.tasks:
            empty = QLabel("No tasks planned for today. Add a task to get started.")
            empty.setObjectName("muted")
            empty.setWordWrap(True)
            self.task_list.addWidget(empty)
        elif len(plan.tasks) > 5:
            more = QLabel(f"And {len(plan.tasks) - 5} more in your daily plan")
            more.setObjectName("muted")
            self.task_list.addWidget(more)
        self.task_list.addStretch(1)

    def _render_current_focus(self) -> None:
        state = self._monitoring_service.state
        app_name = self._monitoring_service.current_app_name
        host = self._browser_activity.current_host if self._browser_activity else None
        if state is MonitoringState.ACTIVE and app_name:
            self.current_app_label.setText(f"Application · {app_name}")
        elif state is MonitoringState.ACTIVE:
            self.current_app_label.setText("Waiting for the next app sample")
        else:
            self.current_app_label.setText("Monitoring is not recording")
        self.current_site_label.setText(
            f"Website · {host}" if state is MonitoringState.ACTIVE and host
            else "Website · waiting for a browser sample" if state is MonitoringState.ACTIVE
            else "Website tracking is off"
        )
        current_task = self._today_plan.current_task
        self.current_task_label.setText(
            f"Planned focus · {current_task.title}" if current_task
            else "Planned focus · no current task selected"
        )

    def _render_recent(self, app_events, website_events) -> None:
        _clear_layout(self.recent_list)
        combined = [
            (event.started_at_utc, "App", event.app_name, event.duration_seconds)
            for event in app_events
        ] + [
            (event.started_at_utc, "Website", event.host, event.duration_seconds)
            for event in website_events
        ]
        for started, kind, name, seconds in sorted(combined, reverse=True)[:4]:
            line = QLabel(
                f"{started.astimezone().strftime('%H:%M')}   {kind} · {name}   "
                f"{_format_seconds(seconds)}"
            )
            line.setWordWrap(True)
            self.recent_list.addWidget(line)
        if not combined:
            self.recent_note.setText("No activity has been recorded yet.")
        else:
            self.recent_note.setText("Recent locally stored samples")
        if combined:
            self.recent_list.addStretch(1)

    def _update_monitoring_state(self) -> None:
        state = self._monitoring_service.state
        if state is MonitoringState.ACTIVE:
            value = "active"
        elif state is MonitoringState.PAUSED:
            value = "paused"
        else:
            value = "stopped"
        if value == "active":
            text = "Monitoring is on"
        elif value == "paused":
            text = "Monitoring is paused"
        else:
            text = "Monitoring is off"
        self.monitoring_pill.setText(text)
        self.status_badge.setProperty("state", value)
        self.monitoring_pill.setProperty("state", value)
        self.status_badge.style().unpolish(self.status_badge)
        self.status_badge.style().polish(self.status_badge)

    def _update_clock(self) -> None:
        now = datetime.now().astimezone()
        hour = now.hour
        greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
        self.greeting_label.setText(f"{greeting}!")
        self.date_label.setText(now.strftime("%a, %b %d, %Y"))
        self.clock_label.setText(now.strftime("%I:%M %p").lstrip("0"))


def _create_card(title: str) -> tuple[QFrame, QVBoxLayout]:
    card = QFrame()
    card.setObjectName("card")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(17, 15, 17, 15)
    layout.setSpacing(10)
    heading = QLabel(title)
    heading.setObjectName("cardTitle")
    layout.addWidget(heading)
    return card, layout


def _clear_layout(layout: QVBoxLayout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.deleteLater()
        elif item.layout() is not None:
            _clear_layout(item.layout())


def _format_minutes(minutes: int) -> str:
    hours, remainder = divmod(minutes, 60)
    return f"{hours}h {remainder}m" if hours else f"{remainder}m"


def _format_seconds(seconds: int) -> str:
    hours, remainder = divmod(seconds, 3600)
    minutes = remainder // 60
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m"
    return f"{seconds}s"
