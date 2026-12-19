"""Read and write settings in SQLite."""

from __future__ import annotations

import secrets
from contextlib import closing
from pathlib import Path

from guardian.classification.models import CLOUD_MODELS
from guardian.database.connection import open_database
from guardian.database.schema import DEFAULT_SETTINGS
from guardian.settings.models import AppSettings


class SettingsRepository:
    """Persist Guardian's initial local-only privacy preferences."""

    def __init__(self, database_path: Path | str | None = None) -> None:
        self._database_path = Path(database_path) if database_path is not None else None

    def get_settings(self) -> AppSettings:
        with closing(open_database(self._database_path)) as connection:
            rows = dict(connection.execute("SELECT key, value FROM settings").fetchall())

        return AppSettings(
            cloud_ai_enabled=_parse_bool(rows.get("cloud_ai_enabled", "false")),
            webcam_enabled=_parse_bool(rows.get("webcam_enabled", "false")),
            cloud_provider=rows.get("cloud_provider", "Groq")
            if rows.get("cloud_provider", "Groq") in CLOUD_MODELS else "Groq",
            cloud_model=rows.get("cloud_model") or CLOUD_MODELS.get(
                rows.get("cloud_provider", "Groq"), CLOUD_MODELS["Groq"]
            ),
        )

    def set_cloud_config(self, provider: str, model: str) -> None:
        """Save the selected provider and model together."""
        if provider not in CLOUD_MODELS or not _valid_model(model):
            raise ValueError("Invalid cloud provider or model")
        with closing(open_database(self._database_path)) as connection:
            with connection:
                connection.executemany(
                    "INSERT INTO settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (("cloud_provider", provider), ("cloud_model", model)),
                )

    def set_setting(self, key: str, value: bool) -> None:
        if key not in DEFAULT_SETTINGS:
            raise KeyError(f"Unknown setting: {key}")
        if type(value) is not bool:
            raise TypeError(f"Setting '{key}' must be a bool")

        serialized = "true" if value else "false"
        with closing(open_database(self._database_path)) as connection:
            with connection:
                connection.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, serialized),
                )

    def get_or_create_browser_token(self) -> str:
        """Return Guardian's persistent local browser-pairing token."""
        with closing(open_database(self._database_path)) as connection:
            with connection:
                row = connection.execute(
                    "SELECT value FROM settings WHERE key = 'browser_bridge_token'"
                ).fetchone()
                if row is not None and row["value"]:
                    return row["value"]

                generated = secrets.token_urlsafe(32)
                connection.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO NOTHING",
                    ("browser_bridge_token", generated),
                )
                saved = connection.execute(
                    "SELECT value FROM settings WHERE key = 'browser_bridge_token'"
                ).fetchone()
                return saved["value"]

    def rotate_browser_token(self) -> str:
        """Replace the local pairing token, revoking previous extension access."""
        token = secrets.token_urlsafe(32)
        with closing(open_database(self._database_path)) as connection:
            with connection:
                connection.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    ("browser_bridge_token", token),
                )
        return token


def _parse_bool(value: str) -> bool:
    if value == "true":
        return True
    if value == "false":
        return False
    raise ValueError("A stored boolean setting has an invalid value")


def _valid_model(value: str) -> bool:
    return (
        isinstance(value, str)
        and 1 <= len(value) <= 100
        and all(character.isalnum() or character in "-_./" for character in value)
        and ".." not in value
    )
