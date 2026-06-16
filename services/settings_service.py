import json
import os

from models.settings import AppSettings


class SettingsService:
    def __init__(self, config_path: str) -> None:
        self.config_path = config_path

    def load(self) -> AppSettings:
        if not os.path.exists(self.config_path):
            settings = AppSettings()
            self.save(settings)
            return settings

        try:
            with open(self.config_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            return AppSettings.from_dict(data)
        except Exception:
            settings = AppSettings()
            self.save(settings)
            return settings

    def save(self, settings: AppSettings) -> None:
        config_dir = os.path.dirname(self.config_path)
        if config_dir and not os.path.exists(config_dir):
            os.makedirs(config_dir)

        with open(self.config_path, "w", encoding="utf-8") as file:
            json.dump(settings.to_dict(), file, ensure_ascii=False, indent=2)
