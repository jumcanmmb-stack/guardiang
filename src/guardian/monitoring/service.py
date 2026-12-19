"""Opt-in state machine for foreground application monitoring."""

from __future__ import annotations

import time
import sqlite3
from collections.abc import Callable
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Protocol

from guardian.classification.models import TaskContext
from guardian.monitoring.models import ActivityCategory, ActivityEvent, DetectedWindow, MonitoringState
from guardian.monitoring.repository import MonitoringRepository

if TYPE_CHECKING:
    from guardian.classification.service import ActivityClassificationService


class WindowDetector(Protocol):
    def detect(self) -> DetectedWindow | None: ...


class MonitoringService:
    """Manage start, pause, resume, stop, and sampled app-duration events."""

    def __init__(
        self,
        repository: MonitoringRepository,
        detector: WindowDetector,
        monotonic_clock: Callable[[], float] = time.monotonic,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        classifier: ActivityClassificationService | None = None,
    ) -> None:
        self._repository = repository
        self._detector = detector
        self._monotonic_clock = monotonic_clock
        self._utc_clock = utc_clock
        self._classifier = classifier
        self._state = MonitoringState.STOPPED
        self._session_id: int | None = None
        self._current_event_id: int | None = None
        self._current_app_name: str | None = None
        self._current_task: TaskContext | None = None
        self._classification_started: datetime | None = None
        self._classification_submitted = False
        self._current_window_handle: int | None = None
        self._event_started_monotonic: float | None = None
        self._state_listeners: list[Callable[[MonitoringState], None]] = []

        self._repository.close_unfinished_sessions()

    @property
    def state(self) -> MonitoringState:
        return self._state

    @property
    def session_id(self) -> int | None:
        return self._session_id

    @property
    def current_app_name(self) -> str | None:
        return self._current_app_name

    def add_state_listener(
        self, listener: Callable[[MonitoringState], None]
    ) -> None:
        if listener not in self._state_listeners:
            self._state_listeners.append(listener)

    def start(self) -> None:
        if self._state is not MonitoringState.STOPPED:
            raise RuntimeError("Monitoring is already active or paused")
        self._session_id = self._repository.start_session(self._utc_now())
        self._state = MonitoringState.ACTIVE
        self._notify_state_changed()

    def sample(self) -> str | None:
        """Capture one foreground app sample only during an active session."""
        if self._state is not MonitoringState.ACTIVE:
            return None

        window = self._detector.detect()
        now_monotonic = self._monotonic_clock()
        now_utc = self._utc_now()

        if window is None:
            self._finish_current_event(now_monotonic, now_utc)
            return None

        task = self._classifier.current_task() if self._classifier else None
        if window.app_name != self._current_app_name or task != self._current_task:
            self._finish_current_event(now_monotonic, now_utc)
            if self._session_id is None:
                raise RuntimeError("Active monitoring session is missing")
            self._current_event_id = self._repository.start_activity_event(
                self._session_id, window.app_name, now_utc,
                task_id=task[0] if task else None,
            )
            self._current_app_name = window.app_name
            self._current_task = task
            self._event_started_monotonic = now_monotonic
            self._classification_started = now_utc
            self._classification_submitted = False

        if self._classifier and not self._classification_submitted:
            self._classification_submitted = self._classifier.submit(
                "app", self._current_event_id, self._classification_started, window.app_name, task
            )

        # Keep the native window handle transient; it is never persisted.
        self._current_window_handle = window.window_handle
        self._update_current_event(now_monotonic, now_utc)
        return self._current_app_name

    def pause(self) -> None:
        if self._state is not MonitoringState.ACTIVE or self._session_id is None:
            raise RuntimeError("Monitoring is not active")
        now_monotonic = self._monotonic_clock()
        now_utc = self._utc_now()
        self._finish_current_event(now_monotonic, now_utc)
        self._repository.set_session_state(self._session_id, MonitoringState.PAUSED.value)
        self._state = MonitoringState.PAUSED
        self._notify_state_changed()

    def resume(self) -> None:
        if self._state is not MonitoringState.PAUSED or self._session_id is None:
            raise RuntimeError("Monitoring is not paused")
        self._repository.set_session_state(self._session_id, MonitoringState.ACTIVE.value)
        self._state = MonitoringState.ACTIVE
        self._notify_state_changed()

    def end(self) -> None:
        if self._state is MonitoringState.STOPPED:
            return
        if self._session_id is None:
            raise RuntimeError("Monitoring session is missing")
        if self._state is MonitoringState.ACTIVE:
            self._finish_current_event(self._monotonic_clock(), self._utc_now())
        self._repository.end_session(self._session_id, self._utc_now())
        self._session_id = None
        self._state = MonitoringState.STOPPED
        self._notify_state_changed()

    def shutdown(self) -> None:
        """End monitoring before the desktop app closes."""
        self.end()

    def recent_activity(self, limit: int = 100) -> tuple[ActivityEvent, ...]:
        return self._repository.recent_activity(limit)

    def activity_between(self, start: datetime, end: datetime) -> tuple[ActivityEvent, ...]:
        return self._repository.activity_between(start, end)

    def set_category(self, event_id: int, category: ActivityCategory) -> None:
        self._repository.set_category(event_id, category)

    def clear_history(self) -> None:
        if self._state is not MonitoringState.STOPPED:
            raise RuntimeError("End the monitoring session before clearing its history")
        self._repository.clear_history()

    def _finish_current_event(self, now_monotonic: float, now_utc: datetime) -> None:
        self._update_current_event(now_monotonic, now_utc)
        self._current_event_id = None
        self._current_app_name = None
        self._current_task = None
        self._classification_started = None
        self._classification_submitted = False
        self._current_window_handle = None
        self._event_started_monotonic = None

    def _update_current_event(self, now_monotonic: float, now_utc: datetime) -> None:
        if self._current_event_id is None or self._event_started_monotonic is None:
            return
        duration = max(0, int(now_monotonic - self._event_started_monotonic))
        self._repository.update_activity_event(
            self._current_event_id, now_utc, duration
        )

    def _utc_now(self) -> datetime:
        value = self._utc_clock()
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Monitoring clock must return a timezone-aware timestamp")
        return value.astimezone(timezone.utc)

    def _notify_state_changed(self) -> None:
        for listener in tuple(self._state_listeners):
            try:
                listener(self._state)
            except (OSError, RuntimeError, sqlite3.Error, TypeError, ValueError):
                # A browser event write must not prevent an app-monitoring control
                # from completing its state transition.
                continue
