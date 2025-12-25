import json
import os
from typing import Any
from threading import Lock
from valutatrade_hub.infra.settings import SettingsLoader
from datetime import datetime
from valutatrade_hub.logging_config import logger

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



    def load(self, filename: str, default: Any = None) -> Any:
        """Загружает JSON‑файл. Возвращает default, если файл не найден/нечитаем.

        Открывает файл по указанному пути, 
        создает файл, если его нет или он нечитаем
        """
        filepath = SettingsLoader().get_filepath(filename)
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
                # Если файл users или portfolios содержит пустой объект {}, 
                # заменяем на пустой список 
                if filepath in ['users.json', 'portfolios.json']:
                    logger.info(f"Создание нового файла {filepath} с пустым списком.")
                    if not isinstance(data, list):
                        return []
                
                elif filepath == "rates.json":
                    if 'pairs' not in data:
                        logger.info(f"Создание нового файла {filepath} \
                                    с пустым списком.")
                        return {
                            "pairs": {},
                            "last_refresh": datetime.now().isoformat()
                        }
                return data
        
        except (FileNotFoundError, json.JSONDecodeError) as e:
            logger.error(f"Ошибка чтения JSON из {filepath}: {e}")

            # Если файла нет или он нечитаем, 
            # создаем файл с пустым списком для users и portfolios
            if filepath in ['users.json', 'portfolios.json']:
                logger.info(f"Создание нового файла {filepath} с пустым списком.")
                return []
            
            # Для rates.json возвращаем заглушку и обновляем список валют
            elif filepath == "rates.json":
                logger.info(f"Создание нового файла {filepath} \
                            с заглушкой для курсов валют.")
                return {
                    "pairs": {},
                    "last_refresh": datetime.now().isoformat()
                }
            
            return default
    

    def save(self, data: Any, filename: str) -> None:
        """Сохраняет данные в JSON‑файл."""
        filepath = SettingsLoader().get_filepath(filename)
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
