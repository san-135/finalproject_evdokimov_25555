import json
from typing import Any

def load_json(file_path: str) -> Any:
    """
    Открывает файл по указанному пути, 
    создает файл, если его нет или он нечитаем
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
            # Если файл users или portfolios содержит пустой объект {}, 
            # заменяем на пустой список 
            if file_path == 'users.json' or file_path == 'portfolios.json':
                if not isinstance(data, list):
                    return []
            return data
        
    except (FileNotFoundError, json.JSONDecodeError):
        # Если файла нет или он нечитаем, 
        # создаем файл с пустым списком для users и portfolios
        if file_path == 'users.json' or file_path == 'portfolios.json':
            return []
        
        # Для rates.json возвращаем заглушку
        elif file_path == "rates.json":
            return {
                "EUR_USD": {
                "rate": 1.0786,
                "updated_at": "2025-10-09T10:30:00"
                },
                "BTC_USD": {
                "rate": 59337.21,
                "updated_at": "2025-10-09T10:29:42"
                },
                "RUB_USD": {
                "rate": 0.01016,
                "updated_at": "2025-10-09T10:31:12"
                },
                "ETH_USD": {
                "rate": 3720.00,
                "updated_at": "2025-10-09T10:35:00"
                },
                "source": "ParserService",
                "last_refresh": "2025-10-09T10:35:00"
                }

def save_json(data: Any, file_path: str):
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def generate_user_id() -> int:
    users = load_json('data/users.json')
    return (max(user['user_id'] for user in users) + 1) if users else 1
