"""Opt-in browser activity service tied to the desktop monitoring session."""

from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from guardian.browser.repository import BrowserRepository
from guardian.classification.models import TaskContext
from guardian.monitoring.models import MonitoringState
from guardian.monitoring.service import MonitoringService

if TYPE_CHECKING:
    from guardian.classification.service import ActivityClassificationService

_HOST_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$|^[a-z0-9]$")


class BrowserActivityService:
    """Receive host-only browser samples while Guardian monitoring is active."""

    STALE_AFTER_SECONDS = 75

    def __init__(
        self,
        repository: BrowserRepository,
        monitoring_service: MonitoringService,
        monotonic_clock: Callable[[], float] = time.monotonic,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        classifier: ActivityClassificationService | None = None,
    ) -> None:
        self._repository = repository
        self._monitoring = monitoring_service
        self._monotonic_clock = monotonic_clock
        self._utc_clock = utc_clock
        self._classifier = classifier
        self._lock = threading.RLock()
        self._event_id: int | None = None
        self._host: str | None = None
        self._current_task: TaskContext | None = None
        self._classification_started: datetime | None = None
        self._classification_submitted = False
        self._started_monotonic: float | None = None
        self._last_sample_monotonic: float | None = None
        self._last_sample_utc: datetime | None = None
        self._monitoring.add_state_listener(self._on_monitoring_state_changed)

    @property
    def current_host(self) -> str | None:
        with self._lock:
            self._expire_if_stale()
            return self._host

    @property
    def is_connected(self) -> bool:
        with self._lock:
            self._expire_if_stale()
            if self._last_sample_monotonic is None:
                return False
            return (
                self._monitoring.state is MonitoringState.ACTIVE
                and self._monotonic_clock() - self._last_sample_monotonic
                <= self.STALE_AFTER_SECONDS
            )

    def record_host(self, host: str | None) -> bool:
        """Record a validated hostname or close the current browser event."""
        normalized = _normalize_host(host) if host is not None else None
        now_monotonic = self._monotonic_clock()
        now_utc = self._utc_now()
        with self._lock:
            self._last_sample_monotonic = now_monotonic
            self._last_sample_utc = now_utc
            if (
                self._monitoring.state is not MonitoringState.ACTIVE
                or self._monitoring.session_id is None
            ):
                self._finish_current(now_monotonic, now_utc)
                return False

            if normalized is None:
                self._finish_current(now_monotonic, now_utc)
                return True

            task = self._classifier.current_task() if self._classifier else None
            if normalized != self._host or task != self._current_task:
                self._finish_current(now_monotonic, now_utc)
                event_id = self._repository.start_event(
                    self._monitoring.session_id, normalized, now_utc,
                    task_id=task[0] if task else None,
                )
                self._event_id = event_id
                self._host = normalized
                self._current_task = task
                self._started_monotonic = now_monotonic
                self._classification_started = now_utc
                self._classification_submitted = False

            if self._classifier and not self._classification_submitted:
                self._classification_submitted = self._classifier.submit(
                    "website", self._event_id, self._classification_started, normalized, task
                )

            self._update_current(now_monotonic, now_utc)
            return True

    def close_current(self) -> None:
        with self._lock:
            now_monotonic = self._monotonic_clock()
            now_utc = self._utc_now()
            self._finish_current(now_monotonic, now_utc)

    def _on_monitoring_state_changed(self, state: MonitoringState) -> None:
        if state is not MonitoringState.ACTIVE:
            self.close_current()
            with self._lock:
                self._last_sample_monotonic = None
                self._last_sample_utc = None

    def _expire_if_stale(self) -> None:
        if (
            self._event_id is not None
            and self._last_sample_monotonic is not None
            and self._last_sample_utc is not None
            and self._monotonic_clock() - self._last_sample_monotonic
            > self.STALE_AFTER_SECONDS
        ):
            self._finish_current(
                self._last_sample_monotonic,
                self._last_sample_utc,
            )

    def _finish_current(self, now_monotonic: float, now_utc: datetime) -> None:
        self._update_current(now_monotonic, now_utc)
        self._event_id = None
        self._host = None
        self._current_task = None
        self._classification_started = None
        self._classification_submitted = False
        self._started_monotonic = None

    def _update_current(self, now_monotonic: float, now_utc: datetime) -> None:
        if self._event_id is None or self._started_monotonic is None:
            return
        duration = max(0, int(now_monotonic - self._started_monotonic))
        self._repository.update_event(self._event_id, now_utc, duration)

    def _utc_now(self) -> datetime:
        value = self._utc_clock()
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Browser activity clock must return a timezone-aware timestamp")
        return value.astimezone(timezone.utc)


def _normalize_host(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("Browser host must be text")
    host = value.strip().lower().rstrip(".")
    if not host or len(host) > 253 or any(not _HOST_LABEL.fullmatch(label) for label in host.split(".")):
        raise ValueError("Browser host must be a valid hostname only")
    return host
