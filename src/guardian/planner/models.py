"""Typed daily planner data models."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class PlannedTask:
    id: int
    title: str
    planned_minutes: int
    position: int
    is_complete: bool
    is_current: bool


@dataclass(frozen=True, slots=True)
class DailyPlan:
    plan_date: date
    tasks: tuple[PlannedTask, ...] = ()

    @property
    def planned_minutes(self) -> int:
        return sum(task.planned_minutes for task in self.tasks)

    @property
    def completed_count(self) -> int:
        return sum(task.is_complete for task in self.tasks)

    @property
    def current_task(self) -> PlannedTask | None:
        return next((task for task in self.tasks if task.is_current), None)
