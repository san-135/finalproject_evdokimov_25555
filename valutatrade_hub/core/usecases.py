import hashlib
from datetime import datetime
from typing import Optional, Dict, Any

from valutatrade_hub.parser_service.config import ParserConfig

from .models import User, Portfolio, Wallet
from .utils import load_json, save_json, generate_user_id
from valutatrade_hub.core.currencies import get_currency, load_currencies_from_rates
from valutatrade_hub.core.exceptions import InsufficientFundsError
from valutatrade_hub.decorators import log_action
from valutatrade_hub.infra.database import DatabaseManager
from valutatrade_hub.logging_config import logger




def register_user(username: str, password: str) -> None:
    """
    Регистрирует нового пользователя.
    
    Args:
        username: имя пользователя
        password: пароль (минимум 4 символа)
    
    Raises:
        ValueError: если имя занято или пароль слишком короткий
    """
    users = load_json('data/users.json')
    
    if not isinstance(users, list):
        users = []
    
    if any(user['username'] == username for user in users):
        raise ValueError(f"Имя пользователя '{username}' уже занято.")
    
    if len(password) < 4:
        raise ValueError("Пароль должен быть не короче 4 символов.")
    
    salt = hashlib.sha256(str(datetime.now()).encode()).hexdigest()[:8]
    hashed_password = User._hash_password(password, salt)
    user_id = generate_user_id()
    
    new_user = {
        "user_id": user_id,
        "username": username,
        "hashed_password": hashed_password,
        "salt": salt,
        "registration_date": datetime.now().isoformat()
    }
    
    users.append(new_user)  # Теперь безопасно: users гарантированно list
    save_json(users, 'data/users.json')



def login_user(username: str, password: str) -> Optional[User]:
    """
    Выполняет вход пользователя.
    
    Args:
        username: имя пользователя
        password: пароль
        
    Returns:
        Объект User при успешном входе, None при ошибке
    """
    users = load_json('data/users.json')
    user_data = next((u for u in users if u['username'] == username), None)
    
    if not user_data:
        return None
    
    user = User(
        user_id=user_data['user_id'],
        username=user_data['username'],
        hashed_password=user_data['hashed_password'],
        salt=user_data['salt'],
        registration_date=datetime.fromisoformat(user_data['registration_date'])
    )
    
    if user.verify_password(password):
        return user
    return None



def get_portfolio(user_id: int) -> Portfolio:
    """
    Загружает портфель пользователя.
    
    Args:
        user_id: ID пользователя
        
    Returns:
        Объект Portfolio
    """
    portfolios = load_json('data/portfolios.json')

    portfolio_data = next((p for p in portfolios if p['user_id'] == user_id), None)
    
    portfolio = Portfolio(user_id)
    
    if portfolio_data and 'wallets' in portfolio_data:
        for currency, data in portfolio_data['wallets'].items():
            wallet = Wallet(currency, data['balance'])
            portfolio._wallets[currency] = wallet
    
    return portfolio



def save_portfolio(portfolio: Portfolio) -> None:
    """
    Сохраняет портфель пользователя.
    
    Args:
        portfolio: объект Portfolio
    """
    portfolios = load_json('data/portfolios.json')
    updated_portfolios = []
    
    for p in portfolios:
        if p['user_id'] == portfolio.user:
            p['wallets'] = {
                currency: wallet.get_balance_info()
                for currency, wallet in portfolio.wallets.items()
            }
        updated_portfolios.append(p)
    
    save_json(updated_portfolios, 'data/portfolios.json')



def get_portfolio_total_value(user_id: int, base_currency: str = 'USD') -> float:
    """
    Возвращает общую стоимость портфеля в базовой валюте.
    
    Args:
        user_id: ID пользователя
        base_currency: базовая валюта для конвертации (по умолчанию USD)
        
    Returns:
        Общая стоимость в базовой валюте
    """
    portfolio = get_portfolio(user_id)
    return portfolio.get_total_value(base_currency)



def add_currency_to_portfolio(user_id: int, currency_code: str) -> None:
    """
    Добавляет новую валюту в портфель пользователя.
    
    Args:
        user_id: ID пользователя
        currency_code: код валюты
        
    Raises:
        ValueError: если валюта уже существует
    """
    portfolio = get_portfolio(user_id)
    portfolio.add_currency(currency_code)
    save_portfolio(portfolio)



@log_action("BUY", verbose=True)
def buy_currency(user_id: int, currency_code: str, amount: float, 
                 rate: float = None) -> None:
    if amount <= 0:
        raise ValueError("Amount must be positive")
    
    currency = get_currency(currency_code)  # Проверяет существование валюты
    
    db = DatabaseManager()
    portfolios = db.load("portfolios.json", default=[])
    
    portfolio = next((p for p in portfolios if p["user_id"] == user_id), None)
    if not portfolio:
        raise ValueError(f"Portfolio for user {user_id} not found")
    
    # Автосоздание кошелька
    if currency_code not in portfolio["wallets"]:
        portfolio["wallets"][currency_code] = 0.0
    
    portfolio["wallets"][currency_code] += amount
    db.save(portfolios, "portfolios.json")


@log_action("SELL", verbose=True)
def sell_currency(user_id: int, currency_code: str, amount: float) -> None:
    if amount <= 0:
        raise ValueError("Amount must be positive")
    currency = get_currency(currency_code)
    
    db = DatabaseManager()
    portfolios = db.load("portfolios.json", default=[])
    portfolio = next((p for p in portfolios if p["user_id"] == user_id), None)
    if not portfolio:
        raise ValueError(f"Portfolio for user {user_id} not found")
    
    current_balance = portfolio["wallets"].get(currency_code, 0.0)
    if current_balance < amount:
        raise InsufficientFundsError(current_balance, amount, currency_code)
    
    portfolio["wallets"][currency_code] -= amount
    db.save(portfolios, "portfolios.json")


def add_currency_to_portfolio(user_id: int, currency_code: str, 
                              initial_balance: float = 0.0) -> None:
    try:
        portfolio = get_portfolio(user_id)
        portfolio.add_currency_with_balance(currency_code, initial_balance)
        save_portfolio(portfolio)
    except ValueError as e:
        raise ValueError(f"Ошибка при добавлении валюты: {str(e)}")



def get_rate(from_code: str, to_code: str) -> Optional[Dict[str, Any]]:
    """
    Получает текущий курс обмена через USD как базовую валюту.
    Использует только локально сохранённые данные (без API‑запросов).

    Args:
        from_code: код исходной валюты (например, 'EUR')
        to_code: код целевой валюты (например, 'BTC')

    Returns:
        Словарь с информацией о курсе или None, если курс недоступен
    """
    from_code = from_code.upper()
    to_code = to_code.upper()

    # Случай: валюта → сама себя
    if from_code == to_code:
        return {
            "rate": 1.0,
            "from": from_code,
            "to": to_code,
            "timestamp": datetime.now().timestamp(),
            "source": "local",
            "meta": {"note": "same_currency"}
        }

    # Загрузка локальных курсов из rates.json
    db = DatabaseManager()
    try:
        data = db.load("rates.json", default={})
    except Exception as e:
        logger.error(f"Не удалось загрузить rates.json: {e}")
        return None

    if not data or "pairs" not in data:
        logger.warning("Локальный кеш rates.json пуст или не содержит раздела 'pairs'. "
                       "Попробуйте обновить данные командой update-rates")
        return None

    pairs = data["pairs"]  # Словарь пар валют → данные
    
    # Если from_code — это USD
    if from_code == "USD":
        try:
            rate_to_info = pairs.get(key_to)
            if not rate_to_info:
                raise KeyError(f"Курс {key_to} не найден")
            rate_to = float(rate_to_info["rate"])

        except (KeyError, TypeError, ValueError) as e:
            logger.warning(f"Не найден или некорректен курс для {to_code}: {e}")
            return None
        
        calculated_rate = 1 / rate_to  # USD→to

        logger.info(f"Получен курс USD→{to_code}: {calculated_rate:.6f}")
        return {
            "rate": calculated_rate,
            "from": from_code,
            "to": to_code,
            "timestamp": datetime.now().timestamp(),
            "source": rate_to_info["source"],
            "meta": {
                "note": "direct_rate_found",
                "updated_at": rate_to_info["updated_at"]
            }
        }

    # Если to_code — это USD
    if to_code == "USD":
        try:
            rate_from_info = pairs.get(key_from)
            if not rate_from_info:
                raise KeyError(f"Курс {key_from} не найден")
            rate_from = float(rate_from_info["rate"])

        except (KeyError, TypeError, ValueError) as e:
            logger.warning(f"Не найден или некорректен курс для {from_code}: {e}")
            return None
        calculated_rate = rate_from  # from→USD
        logger.info(f"Получен курс {from_code}→USD: {calculated_rate:.6f}")
        return {
            "rate": calculated_rate,
            "from": from_code,
            "to": to_code,
            "timestamp": datetime.now().timestamp(),
            "source": rate_from_info["source"],
            "meta": {
                "note": "direct_rate_found",
                "updated_at": rate_from_info["updated_at"]
            }
        }
    
    # Формируем ключи вида "ВАЛЮТА_USD"
    key_from = f"{from_code}_USD"
    key_to = f"{to_code}_USD"

    # Получаем курсы USD→from и USD→to
    try:
        rate_from_info = pairs.get(key_from)
        if not rate_from_info:
            raise KeyError(f"Курс {key_from} не найден")
        rate_from = float(rate_from_info["rate"])

        rate_to_info = pairs.get(key_to)
        if not rate_to_info:
            raise KeyError(f"Курс {key_to} не найден")
        rate_to = float(rate_to_info["rate"])
    except (KeyError, TypeError, ValueError) as e:
        logger.warning(f"Не найдены или некорректны курсы "
                       f"для {from_code} или {to_code}: {e}")
        return None
    

    # Пересчёт через USD: from → USD → to
    # Формула: rate = (from → USD) / (to → USD)
    try:
        calculated_rate = rate_from / rate_to
    except ZeroDivisionError:
        logger.warning(f"Нулевой курс для {to_code} (деление на ноль)")
        return None

    # Формируем результат
    result = {
        "rate": calculated_rate,
        "from": from_code,
        "to": to_code,
        "timestamp": datetime.now().timestamp(),
        "source": f"{rate_from_info['source']}/{rate_to_info['source']}",
        "meta": {
            "base": "USD",
            "usd_rate_from": rate_from,      # USD→from
            "usd_rate_to": rate_to,        # USD→to
            "calculation": f"{from_code}/{to_code} = {rate_from} / {rate_to}",
            "updated_at_from": rate_from_info["updated_at"],
            "updated_at_to": rate_to_info["updated_at"]
        }
    }

    logger.info(f"Рассчитан курс {from_code}→{to_code}: {calculated_rate:.6f} (через USD)")
    return result




def update_rates(rates_data: Dict[str, Any]) -> None:
    """
    Обновляет курсы валют в хранилище.
    
    Args:
        rates_data: словарь с новыми курсами
    """
    current_rates = load_json(ParserConfig.RATES_FILE_PATH)
    
    for key, value in rates_data.items():
        if not isinstance(value, dict)  \
            or 'rate' not in value      \
            or 'updated_at' not in value:
            raise ValueError(f"Некорректные данные для курса {key}")
        current_rates[key] = value
    
    current_rates['last_refresh'] = datetime.now().isoformat()
    save_json(current_rates, ParserConfig.RATES_FILE_PATH)
    load_currencies_from_rates()
