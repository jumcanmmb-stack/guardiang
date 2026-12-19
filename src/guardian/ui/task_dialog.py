"""Dialog for creating and editing a planned task."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
)

from guardian.planner.models import PlannedTask


class TaskDialog(QDialog):
    """Collect a task name and planned duration in hours and minutes."""

    def __init__(self, parent=None, task: PlannedTask | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Edit task" if task else "Add task")
        self.setModal(True)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.title_input = QLineEdit()
        self.title_input.setMaxLength(200)
        self.title_input.setPlaceholderText("For example, Applied Mathematics")
        form.addRow("Task", self.title_input)

        duration_layout = QHBoxLayout()
        self.hours_input = QSpinBox()
        self.hours_input.setRange(0, 24)
        self.hours_input.setSuffix(" h")
        self.minutes_input = QSpinBox()
        self.minutes_input.setRange(0, 59)
        self.minutes_input.setSuffix(" min")
        duration_layout.addWidget(self.hours_input)
        duration_layout.addWidget(self.minutes_input)
        form.addRow("Planned duration", duration_layout)
        layout.addLayout(form)

        self.validation_label = QLabel()
        self.validation_label.setWordWrap(True)
        layout.addWidget(self.validation_label)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if task is None:
            self.hours_input.setValue(1)
        else:
            self.title_input.setText(task.title)
            hours, minutes = divmod(task.planned_minutes, 60)
            self.hours_input.setValue(hours)
            self.minutes_input.setValue(minutes)

        self.title_input.setFocus()

    @property
    def task_title(self) -> str:
        return self.title_input.text().strip()

    @property
    def planned_minutes(self) -> int:
        return self.hours_input.value() * 60 + self.minutes_input.value()

    def accept(self) -> None:
        if not self.task_title:
            self.validation_label.setText("Enter a task name.")
            self.title_input.setFocus()
            return
        if self.planned_minutes < 1:
            self.validation_label.setText("Choose a duration of at least one minute.")
            self.minutes_input.setFocus()
            return
        if self.planned_minutes > 1440:
            self.validation_label.setText("A task duration cannot exceed 24 hours.")
            self.minutes_input.setFocus()
            return
        super().accept()
