"""Summarize recorded foreground time without counting browser time twice."""

from datetime import datetime, timedelta

from guardian.browser.models import BrowserEvent
from guardian.monitoring.models import ActivityCategory, ActivityEvent

_BROWSERS = {"chrome", "msedge", "chromium", "brave", "opera", "vivaldi"}


def category_seconds(
    apps: tuple[ActivityEvent, ...], websites: tuple[BrowserEvent, ...],
    start: datetime, end: datetime,
) -> dict[ActivityCategory, int]:
    """Use website categories within foreground browser intervals."""
    totals = {category: 0 for category in ActivityCategory}
    sites = sorted(websites, key=lambda event: event.started_at_utc)
    cursor = start
    for app in sorted(apps, key=lambda event: event.started_at_utc):
        left = max(start, cursor, app.started_at_utc)
        right = min(end, app.ended_at_utc, app.started_at_utc + timedelta(seconds=app.duration_seconds))
        if right <= left:
            continue
        position = left
        if app.app_name.casefold() in _BROWSERS:
            for site in sites:
                site_end = min(
                    site.ended_at_utc,
                    site.started_at_utc + timedelta(seconds=site.duration_seconds),
                )
                site_left = max(position, site.started_at_utc)
                site_right = min(right, site_end)
                if site_right <= site_left:
                    continue
                totals[app.category] += int((site_left - position).total_seconds())
                totals[site.category] += int((site_right - site_left).total_seconds())
                position = site_right
                if position >= right:
                    break
        totals[app.category] += int((right - position).total_seconds())
        cursor = right
    return totals
