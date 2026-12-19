"""Coordinate optional classification without delaying local monitoring."""

from __future__ import annotations

import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime

from guardian.browser.repository import BrowserRepository
from guardian.classification.models import ActivityKind, TaskContext
from guardian.classification.providers import (
    ClassificationUnavailable,
    classify_activity,
    provider_configured,
)
from guardian.monitoring.models import ActivityCategory, MonitoringState
from guardian.monitoring.repository import MonitoringRepository
from guardian.planner.repository import PlannerRepository
from guardian.settings.repository import SettingsRepository


class ActivityClassificationService:
    """Use the current plan as context and leave uncertain events for review."""

    def __init__(
        self, settings: SettingsRepository, planner: PlannerRepository,
        apps: MonitoringRepository, websites: BrowserRepository,
    ) -> None:
        self._settings = settings
        self._planner = planner
        self._repositories = {"app": apps, "website": websites}
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="GuardianAI")
        self._lock = threading.Lock()
        self._pending: dict[tuple, list[tuple[ActivityKind, int, datetime]]] = {}
        self._cache: dict[tuple, tuple[float, ActivityCategory]] = {}
        self._retry_after = 0.0
        self._closed = False
        self._active = False
        self._generation = 0

    def on_monitoring_state(self, state: MonitoringState) -> None:
        with self._lock:
            self._active = state is MonitoringState.ACTIVE
            self._generation += 1

    def current_task(self) -> TaskContext | None:
        try:
            task = self._planner.get_plan(date.today()).current_task
            return (task.id, task.title) if task else None
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            return None

    def submit(
        self, kind: ActivityKind, event_id: int, started: datetime,
        name: str, task: TaskContext | None,
    ) -> bool:
        """Queue only opted in, task aware requests. Repeated events share a result."""
        if task is None:
            return False
        try:
            settings = self._settings.get_settings()
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            return False
        if not settings.cloud_ai_enabled or not provider_configured(settings.cloud_provider):
            return False
        event = (kind, event_id, started)
        cached = None
        with self._lock:
            now = time.monotonic()
            if self._closed or not self._active or now < self._retry_after:
                return False
            key = (self._generation, settings.cloud_provider, settings.cloud_model, task[1], kind, name)
            entry = self._cache.get(key)
            if entry and entry[0] > now:
                cached = entry[1]
            elif key in self._pending:
                self._pending[key].append(event)
                return True
            elif len(self._pending) < 16:
                self._pending[key] = [event]
                self._executor.submit(self._classify, key)
                return True
            else:
                return False
        if cached is not None:
            self._save(event, cached)
            return True
        return False

    def _classify(self, key: tuple) -> None:
        generation, provider, model, task, kind, name = key
        category = None
        failed = False
        try:
            settings = self._settings.get_settings()
            with self._lock:
                active = self._active and generation == self._generation and not self._closed
            if (
                active and settings.cloud_ai_enabled
                and settings.cloud_provider == provider
                and settings.cloud_model == model
            ):
                category = classify_activity(provider, model, task, kind, name)
        except (ClassificationUnavailable, OSError, RuntimeError, sqlite3.Error, ValueError):
            failed = True
        with self._lock:
            events = self._pending.pop(key, [])
            if failed:
                self._retry_after = time.monotonic() + 60
            if category is not None and not self._closed and self._active and generation == self._generation:
                if len(self._cache) >= 128:
                    self._cache.clear()
                self._cache[key] = (time.monotonic() + 900, category)
            else:
                events = []
        for event in events:
            self._save(event, category)

    def _save(self, event: tuple[ActivityKind, int, datetime], category: ActivityCategory) -> None:
        kind, event_id, started = event
        try:
            self._repositories[kind].set_category(event_id, category, automatic_at=started)
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            pass

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self._pending.clear()
        self._executor.shutdown(wait=False, cancel_futures=True)
