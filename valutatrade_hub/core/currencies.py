import os
from valutatrade_hub.core.exceptions import CurrencyNotFoundError
from abc import ABC, abstractmethod
from typing import Dict

from valutatrade_hub.core.utils import load_json
from valutatrade_hub.infra.settings import SettingsLoader

from valutatrade_hub.infra.database import DatabaseManager
from valutatrade_hub.parser_service.config import ParserConfig

class Currency(ABC):
    def __init__(self, code: str, source: str = None):
        if not code or not isinstance(code, str) \
                    or not (2 <= len(code) <= 5) \
                    or not code.isupper():
            raise ValueError("code must be 2–5 uppercase letters")
        self.source = source
        self.code = code

    @abstractmethod
    def get_display_info(self) -> str:
        pass



class SomeCurrencyType(Currency):
    def __init__(self, source: str, code: str):
        super().__init__(code, source)

    def get_display_info(self) -> str:
        return f"{self.code} (source: {self.source})"
    


class FiatCurrency(Currency):
    def __init__(self, source: str, code: str):
        super().__init__(code, source)

    def get_display_info(self) -> str:
        return f"[FIAT] {self.code} (source: {self.source})"


class CryptoCurrency(Currency):
    def __init__(self, source: str, code: str):
        super().__init__(code, source)

    def get_display_info(self) -> str:
        return f"[CRYPTO] {self.code} (source: {self.source})"


# Реестр валют
_CURRENCIES: Dict[str, Currency] = {}


def register_currency(currency: Currency):
    _CURRENCIES[currency.code] = currency

def get_currency(code: str) -> Currency:
    code = code.upper()
    if code not in _CURRENCIES:
        raise CurrencyNotFoundError(code)
    return _CURRENCIES[code]

# Автозагрузка валют из rates.json при старте
def load_currencies_from_rates():
    rates_data = load_json(ParserConfig.RATES_FILE_PATH)
    CurrType = SomeCurrencyType
    if 'pairs' in rates_data:
        for pair in rates_data['pairs']:
            from_curr, to_curr = pair.split('_')
            pair_source = pair["source"]
            match pair_source:
                case "CoinGecko":
                    CurrType = FiatCurrency
                case "ExchangeRate-API":
                    CurrType = CryptoCurrency
            if from_curr not in _CURRENCIES:
                register_currency(CurrType(from_curr, pair_source))
            if to_curr not in _CURRENCIES:
                register_currency(CurrType(to_curr))

