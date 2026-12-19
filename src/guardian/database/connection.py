"""SQLite connection creation and initialization."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from guardian.database.schema import initialize_schema
from guardian.paths import get_database_path


def open_database(path: Path | str | None = None) -> sqlite3.Connection:
    """Open and initialize the local database, optionally at an explicit path."""
    database_path = Path(path) if path is not None else get_database_path()
    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(database_path, timeout=5.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        initialize_schema(connection)
    except Exception:
        connection.close()
        raise
    return connection
