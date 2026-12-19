"""Tests for settings defaults and persistence."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from guardian.settings.models import AppSettings
from guardian.settings.repository import SettingsRepository


class SettingsRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self._temporary_directory.name) / "guardian.sqlite3"
        self.repository = SettingsRepository(self.database_path)

    def tearDown(self) -> None:
        self._temporary_directory.cleanup()

    def test_preferences_default_to_off(self) -> None:
        self.assertEqual(self.repository.get_settings(), AppSettings())

    def test_setting_is_preserved_after_reloading_repository(self) -> None:
        self.repository.set_setting("cloud_ai_enabled", True)

        reloaded = SettingsRepository(self.database_path)

        self.assertTrue(reloaded.get_settings().cloud_ai_enabled)
        self.assertFalse(reloaded.get_settings().webcam_enabled)

    def test_unknown_setting_is_rejected(self) -> None:
        with self.assertRaises(KeyError):
            self.repository.set_setting("unknown", True)

    def test_non_boolean_setting_is_rejected(self) -> None:
        with self.assertRaises(TypeError):
            self.repository.set_setting("webcam_enabled", "yes")  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
