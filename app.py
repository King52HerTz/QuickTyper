import os
import tkinter as tk

from services.settings_service import SettingsService
from ui.main_window import MainWindow


def main() -> None:
    root = tk.Tk()
    config_path = os.path.join(os.path.dirname(__file__), "config", "settings.json")
    settings_service = SettingsService(config_path)
    MainWindow(root, settings_service)
    root.mainloop()


if __name__ == "__main__":
    main()
