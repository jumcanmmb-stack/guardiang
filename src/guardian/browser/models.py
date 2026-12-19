"""Browser activity records with website hosts only."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from guardian.monitoring.models import ActivityCategory


@dataclass(frozen=True, slots=True)
class BrowserEvent:
    id: int
    session_id: int
    host: str
    category: ActivityCategory
    started_at_utc: datetime
    ended_at_utc: datetime
    duration_seconds: int
    task_id: int | None = None
