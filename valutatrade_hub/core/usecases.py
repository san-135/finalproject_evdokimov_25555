import hashlib
from datetime import datetime
from typing import Optional, Dict, Any

from .models import User, Portfolio, Wallet
from .utils import load_json, save_json, generate_user_id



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



def buy_currency(user_id: int, currency: str, amount: float) -> None:
    """
    Покупает валюту (увеличивает баланс кошелька).
    
    Args:
        user_id: ID пользователя
        currency: код валюты
        amount: количество валюты для покупки
        
    Raises:
        ValueError: при некорректных данных
    """
    if amount <= 0:
        raise ValueError("Количество валюты должно быть положительным.")
    
    portfolio = get_portfolio(user_id)
    
    # Если кошелька нет — создаем
    if currency not in portfolio.wallets:
        add_currency_to_portfolio(user_id, currency)
    
    wallet = portfolio.get_wallet(currency)
    wallet.deposit(amount)
    
    save_portfolio(portfolio)



def sell_currency(user_id: int, currency: str, amount: float) -> None:
    """
    Продает валюту (уменьшает баланс кошелька).
    
    Args:
        user_id: ID пользователя
        currency: код валюты
        amount: количество валюты для продажи
        
    Raises:
        ValueError: при некорректных данных или недостатке средств
    """
    if amount <= 0:
        raise ValueError("Количество валюты должно быть положительным.")
    
    portfolio = get_portfolio(user_id)
    wallet = portfolio.get_wallet(currency)
    
    if not wallet:
        raise ValueError(f"У вас нет кошелька '{currency}'. Добавьте валюту.")
    
    if wallet.balance < amount:
        raise ValueError(
            f"Недостаточно средств: доступно {wallet.balance:.4f} {currency}, "
            f"требуется {amount:.4f} {currency}"
        )
    
    wallet.withdraw(amount)
    save_portfolio(portfolio)



def get_exchange_rate(from_currency: str, to_currency: str) -> Optional[Dict[str, Any]]:
    """
    Получает текущий курс обмена.
    
    Args:
        from_currency: исходная валюта
        to_currency: целевая валюта
        
    Returns:
        Словарь с информацией о курсе или None, если курс недоступен
    """
    rates = load_json('data/rates.json')
    rate_key = f"{from_currency}_{to_currency}"
    
    if rate_key in rates:
        return rates[rate_key]
    
    # Проверяем обратный курс
    reverse_key = f"{to_currency}_{from_currency}"
    if reverse_key in rates:
        reverse_rate = rates[reverse_key]['rate']
        if reverse_rate != 0:
            return {
                "rate": 1 / reverse_rate,
                "updated_at": rates[reverse_key]['updated_at']
            }
    
    return None



def update_rates(rates_data: Dict[str, Any]) -> None:
    """
    Обновляет курсы валют в хранилище.
    
    Args:
        rates_data: словарь с новыми курсами
    """
    current_rates = load_json('data/rates.json')
    
    for key, value in rates_data.items():
        if not isinstance(value, dict)  \
            or 'rate' not in value      \
            or 'updated_at' not in value:
            raise ValueError(f"Некорректные данные для курса {key}")
        current_rates[key] = value
    
    current_rates['last_refresh'] = datetime.now().isoformat()
    save_json(current_rates, 'data/rates.json')
