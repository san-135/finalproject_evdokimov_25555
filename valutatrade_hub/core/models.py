import hashlib
from datetime import datetime
from typing import Dict, Optional

from valutatrade_hub.core.currencies import CURRENCIES
from valutatrade_hub.core.exceptions import CurrencyNotFoundError
from valutatrade_hub.infra.database import DatabaseManager
from valutatrade_hub.infra.settings import SettingsLoader
settings = SettingsLoader()


class User:
    def __init__(
            self, 
            user_id: int, 
            username: str, 
            hashed_password: str, 
            salt: str, 
            registration_date: datetime
    ):
        self._user_id = user_id
        self._username = username
        self._hashed_password = hashed_password
        self._salt = salt
        self._registration_date = registration_date

    @property
    def user_id(self) -> int:
        return self._user_id

    @property
    def username(self) -> str:
        return self._username

    @username.setter
    def username(self, value: str):
        if not value:
            raise ValueError("Имя пользователя не может быть пустым.")
        self._username = value

    @property
    def hashed_password(self) -> str:
        return self._hashed_password

    @property
    def salt(self) -> str:
        return self._salt

    @property
    def registration_date(self) -> datetime:
        return self._registration_date

    def get_user_info(self) -> Dict:
        return {
            "user_id": self._user_id,
            "username": self._username,
            "registration_date": self._registration_date.isoformat()
        }

    def change_password(self, old_password: str, new_password: str):
        if not self.verify_password(old_password):
            raise ValueError("Неверный текущий пароль")
        if len(new_password) < 4:
            raise ValueError("Новый пароль должен быть не менее 4 символов")
        self._hashed_password = self._hash_password(new_password, self._salt)

    def verify_password(self, password: str) -> bool:
        return self._hashed_password == self._hash_password(password, self._salt)

    @staticmethod
    def _hash_password(password: str, salt: str) -> str:
        return hashlib.sha256((password + salt).encode()).hexdigest()



class Wallet:
    def __init__(self, currency_code: str, balance: float = 0.0):
        self.currency_code = currency_code
        self._balance = balance

    @property
    def balance(self) -> float:
        return self._balance

    @balance.setter
    def balance(self, value: float):
        if not isinstance(value, (int, float)) or value < 0:
            raise ValueError("Баланс должен быть неотрицательным числом.")
        self._balance = value

    def deposit(self, amount: float):
        if amount <= 0:
            raise ValueError("Сумма пополнения должна быть положительной.")
        self.balance += amount

    def withdraw(self, amount: float):
        if not isinstance(amount, (int, float)) or amount <= 0:
            raise ValueError("Сумма снятия должна быть положительным числом.")

        if self.balance < amount:
            raise ValueError("Недостаточно средств на кошельке.")
        self.balance -= amount

    def get_balance_info(self) -> Dict:
        return {
            "currency_code": self.currency_code,
            "balance": self.balance
        }



class Portfolio:
    def __init__(self, user_id: int):
        self._user_id = user_id
        self._wallets: Dict[str, Wallet] = {}
        self.default_currency = settings.get("default_base_currency")

    @property
    def user(self) -> int:
        return self._user_id

    @property
    def wallets(self) -> Dict[str, Wallet]:
        return self._wallets.copy()
    
    def add_currency(self, currency_code: str, initial_balance: float = 0.0):
        currency_code = currency_code.upper()

        if currency_code not in CURRENCIES \
                and currency_code != settings.get("default_base_currency"):
            raise CurrencyNotFoundError(currency_code)
        
        # Нынешняя логика предполагает возможность свободно внести валюту
        if currency_code in self._wallets:
            self._wallets[currency_code].deposit(initial_balance)
            return
        self._wallets[currency_code] = Wallet(currency_code, initial_balance)
        
        # # Автоматически создаем USD кошелек при регистрации
        # if currency_code != 'USD' and 'USD' not in self._wallets:
        #     self._wallets['USD'] = Wallet('USD', 0.0)

    def get_total_value(self, base_currency: str = 'USD') -> float:
        db = DatabaseManager()
        rates = db.load("rates.json", default={})
        
        total = 0.0
        for currency, wallet in self._wallets.items():
            if currency == base_currency:
                total += wallet.balance
            else:
                rate_key = f"{currency}_{base_currency}"
                if rate_key in rates['pairs']:
                    total += wallet.balance / rates['pairs'][rate_key]['rate']
        return total

    def get_wallet(self, currency_code: str) -> Optional[Wallet]:
        currency_code = currency_code.upper()
        return self._wallets.get(currency_code)
