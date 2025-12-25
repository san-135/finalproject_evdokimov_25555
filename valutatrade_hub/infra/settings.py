import json
import os
from typing import Any
from valutatrade_hub.logging_config import logger



class SettingsLoader:
    _instance = None
    
    # Путь к файлу настроек
    SETTINGS_FILE = os.path.join("data", "settings.json")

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

    def get_filepath(self, filename: str) -> str:
        """Формирует полный путь к файлу в data_dir."""
        return os.path.join(self.get('data_dir', 'data'), filename)

    def load(self):
        """Загружает настройки из файла или создаёт файл с дефолтными значениями."""
        # Проверяем, существует ли файл настроек
        if os.path.exists(self.SETTINGS_FILE):
            try:
                with open(self.SETTINGS_FILE, "r", encoding="utf-8") as f:
                    self._settings = json.load(f)
                return  # Успешно загрузили, дальше не идём
            except (json.JSONDecodeError, IOError) as e:
                logger.error(f"Ошибка чтения файла настроек {self.SETTINGS_FILE}: {e}")
                # Если ошибка — используем дефолты и перезапишем файл

        # Если файла нет или была ошибка — создаём дефолтные настройки
        self._settings = {
            "data_dir": "data",
            "rates_ttl_seconds": 300,
            "default_base_currency": "USD",
            "log_dir": "logs",
            "parser_enabled": True,
            "parser_interval_minutes": 30
        }

        # Сохраняем дефолтные настройки в файл
        try:
            with open(self.SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(self._settings, f, indent=2, ensure_ascii=False)
            logger.info(f"Создан файл настроек: {self.SETTINGS_FILE}")
        except IOError as e:
            logger.error(f"Не удалось создать файл настроек {self.SETTINGS_FILE}: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """
        Возвращает значение настройки по ключу. 
        Если ключа нет — возвращает default.
        """
        return self._settings.get(key, default)

    def set(self, key: str, value: Any) -> None:
        """Устанавливает значение настройки и сохраняет в файл."""
        self._settings[key] = value
        try:
            with open(self.SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(self._settings, f, indent=2, ensure_ascii=False)
        except IOError as e:
            logger.error(f"Не удалось сохранить настройки в {self.SETTINGS_FILE}: {e}")

    def update(self, settings_dict: dict) -> None:
        """Обновляет несколько настроек сразу и сохраняет в файл."""
        self._settings.update(settings_dict)
        try:
            with open(self.SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(self._settings, f, indent=2, ensure_ascii=False)
        except IOError as e:
            logger.error(f"Не удалось сохранить настройки в {self.SETTINGS_FILE}: {e}")

