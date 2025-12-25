from valutatrade_hub.core.exceptions import CurrencyNotFoundError
from abc import ABC, abstractmethod
from typing import Dict

from valutatrade_hub.infra.database import DatabaseManager
from valutatrade_hub.logging_config import logger

from valutatrade_hub.parser_service.config import ParserConfig
config = ParserConfig()
DbManager = DatabaseManager()


class Currency(ABC):
    def __init__(self, code: str, source: str = None):

        self.source = source
        self.code = code

    @abstractmethod
    def get_display_info(self) -> str:
        pass


class SomeCurrencyType(Currency):
    def __init__(self, code: str, source: str = None):
        super().__init__(code, source)

    def get_display_info(self) -> str:
        return f"{self.code} (source: {self.source})"


class FiatCurrency(Currency):
    def __init__(self, code: str, source: str = None):
        super().__init__(code, source)

    def get_display_info(self) -> str:
        return f"[FIAT] {self.code} (source: {self.source})"


class CryptoCurrency(Currency):
    def __init__(self, code: str, source: str = None):
        super().__init__(code, source)

    def get_display_info(self) -> str:
        return f"[CRYPTO] {self.code} (source: {self.source})"


# Реестр валют
CURRENCIES: Dict[str, Currency] = {}


def register_currency(currency: Currency):
    CURRENCIES[currency.code] = currency

def get_currency(code: str) -> Currency:
    code = code.upper()
    if code not in CURRENCIES:
        raise CurrencyNotFoundError(code)
    return CURRENCIES[code]


def load_currencies_from_rates():
    rates_data = DbManager.load(config.RATES_FILE_NAME)
    CurrType = SomeCurrencyType

    if 'pairs' in rates_data:
        for pair, info in rates_data['pairs'].items():
            from_curr, to_curr = pair.split('_')
            pair_source = info['source']
            match pair_source:
                case "CoinGecko":
                    CurrType = CryptoCurrency
                case "ExchangeRate-API":
                    CurrType = FiatCurrency
            if from_curr not in CURRENCIES:
                register_currency(CurrType(from_curr, pair_source))
                logger.info(f"Добавлена валюта: {from_curr}")
            if to_curr not in CURRENCIES:
                register_currency(CurrType(to_curr))
                logger.info(f"Добавлена валюта: {to_curr}")

