from valutatrade_hub.core.exceptions import CurrencyNotFoundError
from abc import ABC, abstractmethod
from typing import Dict

class Currency(ABC):
    def __init__(self, name: str, code: str):
        if not name or not isinstance(name, str):
            raise ValueError("name must be a non‑empty string")
        if not code or not isinstance(code, str) or not (2 <= len(code) <= 5) or not code.isupper():
            raise ValueError("code must be 2–5 uppercase letters")
        self.name = name
        self.code = code

    @abstractmethod
    def get_display_info(self) -> str:
        pass



class FiatCurrency(Currency):
    def __init__(self, name: str, code: str, issuing_country: str):
        super().__init__(name, code)
        if not issuing_country or not isinstance(issuing_country, str):
            raise ValueError("issuing_country must be a non‑empty string")
        self.issuing_country = issuing_country

    def get_display_info(self) -> str:
        return f"[FIAT] {self.code} — {self.name} (Issuing: {self.issuing_country})"



class CryptoCurrency(Currency):
    def __init__(self, name: str, code: str, algorithm: str, market_cap: float):
        super().__init__(name, code)
        if not algorithm or not isinstance(algorithm, str):
            raise ValueError("algorithm must be a non‑empty string")
        if market_cap < 0:
            raise ValueError("market_cap must be >= 0")
        self.algorithm = algorithm
        self.market_cap = market_cap


    def get_display_info(self) -> str:
        mcap_str = f"{self.market_cap:.2e}" if self.market_cap >= 1e9 else f"{self.market_cap:,.0f}"
        return f"[CRYPTO] {self.code} — {self.name} (Algo: {self.algorithm}, MCAP: {mcap_str})"


# Реестр валют
_CURRENCIES: Dict[str, Currency] = {}


def register_currency(currency: Currency):
    _CURRENCIES[currency.code] = currency

def get_currency(code: str) -> Currency:
    code = code.upper()
    if code not in _CURRENCIES:
        raise CurrencyNotFoundError(code)
    return _CURRENCIES[code]


# Пример заполнения реестра (в реальном проекте — из конфига/API)
register_currency(FiatCurrency("US Dollar", "USD", "United States"))
register_currency(FiatCurrency("Euro", "EUR", "Eurozone"))
register_currency(CryptoCurrency("Bitcoin", "BTC", "SHA-256", 1.12e12))
register_currency(CryptoCurrency("Ethereum", "ETH", "Ethash", 4.5e11))
