import json
import os
import tempfile
import unittest

from models.settings import AppSettings
from services.settings_service import SettingsService


class SettingsServiceTests(unittest.TestCase):
    def test_load_creates_default_config_when_missing(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, "config", "settings.json")
            service = SettingsService(config_path)

            settings = service.load()

            self.assertEqual(settings.countdown_seconds, 3)
            self.assertTrue(os.path.exists(config_path))

    def test_save_and_load_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, "config", "settings.json")
            service = SettingsService(config_path)
            expected = AppSettings(
                countdown_seconds=1,
                char_interval=0.05,
                preserve_newlines=False,
                hotkey_enabled=True,
                code_speed_mode="balanced",
            )

            service.save(expected)
            actual = service.load()

            self.assertEqual(actual, expected)

            with open(config_path, "r", encoding="utf-8") as file:
                raw = json.load(file)
            self.assertEqual(raw["countdown_seconds"], 1)
            self.assertEqual(raw["char_interval"], 0.05)
            self.assertEqual(raw["code_speed_mode"], "balanced")

if __name__ == "__main__":
    unittest.main()
