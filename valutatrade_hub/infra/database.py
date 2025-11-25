import json
import os
from typing import Any, Dict, List
from threading import Lock
from valutatrade_hub.infra.settings import SettingsLoader

class DatabaseManager:
    _instance = None
    _lock = Lock()  # Для потокобезопасности при создании экземпляра

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self.data_dir = SettingsLoader().get("data_dir", "data")
        # Обеспечиваем существование директории
        os.makedirs(self.data_dir, exist_ok=True)

    def _get_filepath(self, filename: str) -> str:
        """Формирует полный путь к файлу в data_dir."""
        return os.path.join(self.data_dir, filename)

    def load(self, filename: str, default: Any = None) -> Any:
        """Загружает JSON‑файл. Возвращает default, если файл не найден/нечитаем."""
        filepath = self._get_filepath(filename)
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return default

    def save(self, data: Any, filename: str) -> None:
        """Сохраняет данные в JSON‑файл."""
        filepath = self._get_filepath(filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def update(self, filename: str, update_func) -> None:
        """
        Атомарное обновление файла:
        1. Читаем текущие данные.
        2. Применяем функцию update_func (должна вернуть новые данные).
        3. Сохраняем результат.
        """
        current_data = self.load(filename, default={})
        new_data = update_func(current_data)
        self.save(new_data, filename)
