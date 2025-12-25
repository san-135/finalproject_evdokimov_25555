# import json
# import os
# from typing import Dict, Any
# from valutatrade_hub.logging_config import logger



# def load_json(path: str) -> Dict[Any, Any]:
#     """Загружает JSON из файла. Возвращает пустой словарь, если файл не найден."""
#     if not os.path.exists(path):
#         return {}
#     try:
#         with open(path, "r", encoding="utf-8") as f:
#             return json.load(f)
#     except json.JSONDecodeError as e:
#         logger.error(f"Ошибка чтения JSON из {path}: {e}")
#         return {}

# def save_json(data: Dict[Any, Any], path: str) -> None:
#     """Сохраняет словарь в JSON-файл. Использует временный файл для атомарности."""
#     temp_path = path + ".tmp"
#     try:
#         with open(temp_path, "w", encoding="utf-8") as f:
#             json.dump(data, f, ensure_ascii=False, indent=2)
#         # Переименовываем, заменяя оригинал
#         os.replace(temp_path, path)
#         logger.info(f"Сохранено в {path}")
#     except Exception as e:
#         logger.error(f"Ошибка записи в {path}: {e}")
#         if os.path.exists(temp_path):
#             os.remove(temp_path)
