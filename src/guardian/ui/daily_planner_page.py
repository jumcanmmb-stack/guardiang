"""Daily task planner screen."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import date

from PySide6.QtCore import QDate, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QDateEdit,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from guardian.planner.models import PlannedTask
from guardian.planner.repository import PlannerRepository
from guardian.ui.task_dialog import TaskDialog


class DailyPlannerPage(QWidget):
    """Manage one date's tasks, durations, order, completion, and current task."""

    plan_changed = Signal()

    def __init__(self, repository: PlannerRepository) -> None:
        super().__init__()
        self._repository = repository

        layout = QVBoxLayout(self)
        heading = QLabel("Daily Planner")
        heading.setObjectName("pageTitle")
        layout.addWidget(heading)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Plan for"))
        self.date_picker = QDateEdit()
        self.date_picker.setCalendarPopup(True)
        self.date_picker.setDisplayFormat("dddd, d MMMM yyyy")
        self.date_picker.setDate(QDate.currentDate())
        controls.addWidget(self.date_picker)
        controls.addStretch(1)
        self.add_button = QPushButton("Add task")
        self.add_button.setAccessibleName("Add a task to this day's plan")
        controls.addWidget(self.add_button)
        layout.addLayout(controls)

        self.summary_label = QLabel()
        layout.addWidget(self.summary_label)

        self.empty_label = QLabel("No tasks for this date yet. Add a task to begin planning.")
        layout.addWidget(self.empty_label)

        self.task_table = QTableWidget(0, 4)
        self.task_table.setHorizontalHeaderLabels(
            ["Task", "Planned duration", "Status", "Actions"]
        )
        self.task_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.task_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.task_table.setAlternatingRowColors(True)
        self.task_table.verticalHeader().setVisible(False)
        header = self.task_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.task_table, 1)

        self.status_label = QLabel("Plans are saved locally on this computer.")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.date_picker.dateChanged.connect(lambda _selected_date: self._load_plan())
        self.add_button.clicked.connect(self._add_task)
        self._load_plan()

    def _selected_date(self) -> date:
        return self.date_picker.date().toPython()

    def _load_plan(self) -> None:
        try:
            plan = self._repository.get_plan(self._selected_date())
        except (OSError, RuntimeError, sqlite3.Error, TypeError, ValueError) as error:
            self.task_table.setRowCount(0)
            self.summary_label.setText("This plan could not be loaded.")
            self.empty_label.setVisible(False)
            self.status_label.setText(f"Could not load this plan: {error}")
            return

        self.task_table.setRowCount(len(plan.tasks))
        self.empty_label.setVisible(not plan.tasks)
        completed = plan.completed_count
        total = len(plan.tasks)
        self.summary_label.setText(
            f"{total} task{'s' if total != 1 else ''} · "
            f"{_format_duration(plan.planned_minutes)} planned · "
            f"{completed} of {total} complete"
        )

        for row, task in enumerate(plan.tasks):
            title_item = QTableWidgetItem(task.title)
            self.task_table.setItem(row, 0, title_item)
            self.task_table.setItem(
                row, 1, QTableWidgetItem(_format_duration(task.planned_minutes))
            )
            status = "Completed" if task.is_complete else (
                "Current task" if task.is_current else "Planned"
            )
            self.task_table.setItem(row, 2, QTableWidgetItem(status))
            self.task_table.setCellWidget(row, 3, self._build_actions(task))
            self.task_table.setRowHeight(row, 42)

    def _build_actions(self, task: PlannedTask) -> QWidget:
        actions = QWidget()
        row = QHBoxLayout(actions)
        row.setContentsMargins(2, 1, 2, 1)
        row.setSpacing(3)

        current_button = QToolButton()
        current_button.setText("Current" if task.is_current else "Set current")
        current_button.setToolTip("Choose this as the task you are working on")
        current_button.setAccessibleName(f"Set {task.title} as the current task")
        current_button.setEnabled(not task.is_complete and not task.is_current)
        current_button.clicked.connect(
            lambda _checked=False, task_id=task.id: self._set_current(task_id)
        )
        row.addWidget(current_button)

        complete_button = QToolButton()
        complete_button.setText("Undo" if task.is_complete else "Complete")
        complete_button.setToolTip(
            "Mark this task as not complete" if task.is_complete else "Mark this task complete"
        )
        complete_button.clicked.connect(
            lambda _checked=False, current_task=task: self._toggle_complete(current_task)
        )
        row.addWidget(complete_button)

        edit_button = QToolButton()
        edit_button.setText("Edit")
        edit_button.setAccessibleName(f"Edit {task.title}")
        edit_button.clicked.connect(
            lambda _checked=False, current_task=task: self._edit_task(current_task)
        )
        row.addWidget(edit_button)

        remove_button = QToolButton()
        remove_button.setText("Remove")
        remove_button.setAccessibleName(f"Remove {task.title}")
        remove_button.clicked.connect(
            lambda _checked=False, current_task=task: self._remove_task(current_task)
        )
        row.addWidget(remove_button)

        up_button = QToolButton()
        up_button.setText("↑")
        up_button.setToolTip("Move task up")
        up_button.setAccessibleName(f"Move {task.title} up")
        up_button.setEnabled(task.position > 0)
        up_button.clicked.connect(
            lambda _checked=False, current_task=task: self._move_task(current_task, -1)
        )
        row.addWidget(up_button)

        down_button = QToolButton()
        down_button.setText("↓")
        down_button.setToolTip("Move task down")
        down_button.setAccessibleName(f"Move {task.title} down")
        down_button.setEnabled(task.position < self.task_table.rowCount() - 1)
        down_button.clicked.connect(
            lambda _checked=False, current_task=task: self._move_task(current_task, 1)
        )
        row.addWidget(down_button)
        return actions

    def _add_task(self) -> None:
        dialog = TaskDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._save_change(
                lambda: self._repository.add_task(
                    self._selected_date(), dialog.task_title, dialog.planned_minutes
                )
            )

    def _edit_task(self, task: PlannedTask) -> None:
        dialog = TaskDialog(self, task)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._save_change(
                lambda: self._repository.edit_task(
                    task.id, dialog.task_title, dialog.planned_minutes
                )
            )

    def _remove_task(self, task: PlannedTask) -> None:
        answer = QMessageBox.question(
            self,
            "Remove task",
            f"Remove “{task.title}” from this day's plan?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._save_change(lambda: self._repository.delete_task(task.id))

    def _toggle_complete(self, task: PlannedTask) -> None:
        self._save_change(
            lambda: self._repository.set_task_complete(task.id, not task.is_complete)
        )

    def _set_current(self, task_id: int) -> None:
        self._save_change(lambda: self._repository.set_current_task(task_id))

    def _move_task(self, task: PlannedTask, offset: int) -> None:
        self._save_change(
            lambda: self._repository.reorder_task(task.id, task.position + offset)
        )

    def _save_change(self, operation: Callable[[], object]) -> None:
        try:
            operation()
        except (OSError, RuntimeError, sqlite3.Error, KeyError, TypeError, ValueError):
            self._load_plan()
            self.status_label.setText("Could not save the change. Please try again.")
        else:
            self._load_plan()
            self.status_label.setText("Change saved locally.")
            self.plan_changed.emit()


def _format_duration(minutes: int) -> str:
    hours, remaining_minutes = divmod(minutes, 60)
    if hours and remaining_minutes:
        return f"{hours}h {remaining_minutes}m"
    if hours:
        return f"{hours}h"
    return f"{remaining_minutes}m"
