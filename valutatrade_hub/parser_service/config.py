import os
from dataclasses import dataclass, field
from typing import Tuple, Dict

from valutatrade_hub.infra.database import DatabaseManager

@dataclass
class ParserConfig:
    """Конфигурация Parser Service: ключи, URL, списки валют, пути к файлам."""

    # Базовая валюта
    BASE_CURRENCY: str = "USD"

    # API-ключи
    EXCHANGERATE_API_KEY: str = os.getenv(
        "EXCHANGERATE_API_KEY", 
        default=""
    )
    # CURRENCYFREAKS_API_KEY: str = os.getenv(
    #     "CURRENCYFREAKS_API_KEY", 
    #     default=""
    # )

    # URL API
    COINGECKO_URL: str = "https://api.coingecko.com/api/v3/simple/price"
    EXCHANGERATE_API_URL: str = "https://v6.exchangerate-api.com/v6"

    # Списки валют
    FIAT_CURRENCIES: Tuple[str, ...] = ("EUR", "GBP", "RUB", "JPY", "CNY")
    CRYPTO_CURRENCIES: Tuple[str, ...] = ("BTC", "ETH", "SOL")

    # Соответствие ID для CoinGecko
    CRYPTO_ID_MAP: Dict[str, str] = field(default_factory=lambda: {
        "BTC": "bitcoin",
        "ETH": "ethereum",
        "SOL": "solana",
    })

    REQUEST_TIMEOUT: int = 10  # секунд

    # Пути к файлам данных
    RATES_FILE_PATH: str = DatabaseManager().get_filepath('rates.json')
    HISTORY_FILE_PATH: str = "data/exchange_rates.json"

    # Параметры запросов
    REQUEST_TIMEOUT: int = 10  # секунд
