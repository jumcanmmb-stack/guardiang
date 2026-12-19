"""Monitoring state and local activity data models."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class MonitoringState(str, Enum):
    STOPPED = "stopped"
    ACTIVE = "active"
    PAUSED = "paused"


class ActivityCategory(str, Enum):
    PRODUCTIVE = "Productive"
    NEEDS_CHECKING = "Needs checking"
    LIKELY_DISTRACTION = "Likely distraction"


@dataclass(frozen=True, slots=True)
class DetectedWindow:
    """Transient foreground window details; only app_name is stored."""

    window_handle: int
    process_id: int
    app_name: str


@dataclass(frozen=True, slots=True)
class ActivityEvent:
    id: int
    session_id: int
    app_name: str
    category: ActivityCategory
    started_at_utc: datetime
    ended_at_utc: datetime
    duration_seconds: int
    task_id: int | None = None
