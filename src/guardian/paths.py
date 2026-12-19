"""Resolve user-local application storage paths."""

from __future__ import annotations

import os
from pathlib import Path


def get_data_directory() -> Path:
    """Return Guardian's per-user data directory without creating it."""
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "Guardian"


def get_database_path() -> Path:
    """Return the path for Guardian's SQLite database."""
    return get_data_directory() / "guardian.sqlite3"
