"""
Settings Manager.
Handles loading/saving user preferences to a JSON file.
Uses Singleton pattern to ensure one source of truth.
"""

import json
import os
from .config import AppConfig, MonitorConfig, DatabaseConfig, THEME


class SettingsManager:
    """Singleton class to manage application settings."""
    _instance = None
    FILENAME = "settings.json"

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(SettingsManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self.config = AppConfig()
        self.theme = dict(THEME)

        self._load()
        self._apply_theme_globally()
        self._initialized = True

    def _load(self):
        """Loads settings from JSON if it exists."""
        if os.path.exists(self.FILENAME):
            try:
                with open(self.FILENAME, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                if 'monitor' in data:
                    # Filter only known fields to avoid errors
                    valid_monitor = {k: v for k, v in data['monitor'].items()
                                     if k in MonitorConfig.__dataclass_fields__}
                    self.config.monitor = MonitorConfig(**valid_monitor)
                if 'database' in data:
                    valid_db = {k: v for k, v in data['database'].items()
                                if k in DatabaseConfig.__dataclass_fields__}
                    self.config.database = DatabaseConfig(**valid_db)
                if 'theme' in data:
                    self.theme.update(data['theme'])
            except Exception as e:
                print(f"[Settings] Error loading settings.json: {e}")

    def _apply_theme_globally(self):
        """Updates the global THEME dict so all modules see the new colors."""
        THEME.update(self.theme)

    def save(self):
        """Saves current settings to JSON and applies theme globally."""
        data = {
            'monitor': {
                'poll_sec': self.config.monitor.poll_sec,
                'window': self.config.monitor.window,
                'z_thresh': self.config.monitor.z_thresh,
                'min_samples': self.config.monitor.min_samples,
                'display_limit': self.config.monitor.display_limit
            },
            'database': {
                'max_records': self.config.database.max_records
            },
            'theme': self.theme
        }
        with open(self.FILENAME, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4)

        self._apply_theme_globally()

    def reset_to_defaults(self):
        """Resets settings to hardcoded defaults."""
        self.config = AppConfig()
        self.theme = dict(THEME)
        if os.path.exists(self.FILENAME):
            os.remove(self.FILENAME)
        self._apply_theme_globally()