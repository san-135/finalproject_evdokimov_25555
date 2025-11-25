import json
import os
from typing import Any, Optional

class SettingsLoader:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._settings = {}
        self.load()

    def load(self):
        # Пытаемся загрузить из pyproject.toml или config.json
        try:
            with open("pyproject.toml", "r") as f:
                # Здесь упрощённый парсинг (в реальности — использовать toml)
                self._settings["data_dir"] = "data"
                self._settings["rates_ttl_seconds"] = 300
                self._settings["default_base_currency"] = "USD"
                self._settings["log_dir"] = "logs"
        except FileNotFoundError:
            self._settings = {
                "data_dir": "data",
                "rates_ttl_seconds": 300,
                "default_base_currency": "USD",
                "log_dir": "logs"
            }

    def get(self, key: str, default: Any = None) -> Any:
        return self._settings.get(key, default)

    def reload(self):
        self.load()
