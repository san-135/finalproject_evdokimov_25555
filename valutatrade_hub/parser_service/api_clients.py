import requests
import json
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Dict, Any

from valutatrade_hub.core.exceptions import ApiRequestError
from .config import ParserConfig
from valutatrade_hub.logging_config import logger



class BaseApiClient(ABC):
    """Абстрактный базовый класс для API-клиентов."""

    @abstractmethod
    def fetch_rates(self) -> Dict[str, Dict[str, Any]]:
        """Возвращает словарь курсов в формате {PAIR: {rate, timestamp, source, meta}}."""
        pass
    


class CoinGeckoClient(BaseApiClient):
    """Клиент для работы с CoinGecko API (криптовалюты)."""

    def __init__(self, config: ParserConfig):
        self.config = config

    def fetch_rates(self) -> Dict[str, Dict[str, Any]]:
        try:
            # Формируем параметры запроса
            ids = ",".join(self.config.CRYPTO_ID_MAP.values())
            vs_currencies = self.config.BASE_CURRENCY.lower()

            params = {
                "ids": ids,
                "vs_currencies": vs_currencies
            }
            response = requests.get(
                self.config.COINGECKO_URL,
                params=params,
                timeout=self.config.REQUEST_TIMEOUT
            )

            if response.status_code == 429:
                raise ApiRequestError("CoinGecko API: лимит запросов превышен (429)")
            elif response.status_code != 200:
                raise ApiRequestError(
                    f"CoinGecko API error: {response.status_code} {response.text}"
                )
#  ERROR | coingecko: ERROR - Ошибка при обращении к внешнему API: 
#          Неожиданная ошибка в CoinGecko client: 'NoneType' object has no attribute 'lower'

            data = response.json()
            # Проверка структуры ответа
            if not isinstance(data, dict):
                raise ApiRequestError(f"Некорректный JSON от CoinGecko: {data}")
            
            rates = {}

            timestamp = datetime.now(timezone.utc).isoformat(
                    timespec='seconds').replace('+00:00', 'Z')
            for code, cg_id in self.config.CRYPTO_ID_MAP.items():
                # Проверяем наличие данных для этой криптовалюты
                if cg_id not in data:
                    logger.warning(f"CoinGecko: нет данных для {code} ({cg_id})")
                    continue

                # Проверяем наличие курса в нужной валюте
                if vs_currencies not in data[cg_id]:
                    logger.warning(
                        f"CoinGecko: нет курса {cg_id}→{vs_currencies} (код {code})"
                    )
                    continue

                rate = 1 / data[cg_id][vs_currencies]

                pair = f"{code}_{self.config.BASE_CURRENCY}"
                rates[pair] = {
                    "rate": rate,
                    "timestamp": timestamp,
                    "source": "CoinGecko",
                    "meta": {
                        "raw_id": cg_id,
                        "request_ms": response.elapsed.total_seconds() * 1000,
                        "status_code": response.status_code,
                        "etag": response.headers.get("ETag"),
                        "api_pair": f"{cg_id}->{vs_currencies}"
                    }
                }

            return rates

        except requests.exceptions.RequestException as e:
            raise ApiRequestError(f"Network error with CoinGecko: {e}") from e
        except json.JSONDecodeError as e:
            raise ApiRequestError(f"Ошибка парсинга JSON от CoinGecko: {e}") from e
        except Exception as e:
            raise ApiRequestError(f"Неожиданная ошибка в CoinGecko client: {e}") from e


class ExchangeRateApiClient(BaseApiClient):
    """Клиент для работы с ExchangeRate-API (фиатные валюты)."""

    def __init__(self, config: ParserConfig):
        self.config = config

    def fetch_rates(self) -> Dict[str, Dict[str, Any]]:
        if not self.config.EXCHANGERATE_API_KEY:
            raise ApiRequestError("EXCHANGERATE_API_KEY not set.")


        try:
            url = f"{self.config.EXCHANGERATE_API_URL}/" 		\
            	  f"{self.config.EXCHANGERATE_API_KEY}/latest/" \
            	  f"{self.config.BASE_CURRENCY}"
            response = requests.get(url, timeout=self.config.REQUEST_TIMEOUT)

            if response.status_code != 200:
                raise ApiRequestError(
                    f"ExchangeRate API error: {response.status_code} {response.text}"
                )

            data = response.json()
            if data.get("result") != "success":
                raise ApiRequestError(f"ExchangeRate API result: {data.get('result')}")


            rates = {}
            timestamp = data["time_last_update_utc"]

            for fiat_code in self.config.FIAT_CURRENCIES:
                if fiat_code in data["conversion_rates"]:
                    rate = data["conversion_rates"][fiat_code]
                    pair = f"{fiat_code}_{self.config.BASE_CURRENCY}"
                    rates[pair] = {
                        "rate": rate,
                        "timestamp": timestamp,
                        "source": "ExchangeRate-API",
                        "meta": {
                            "request_ms": response.elapsed.total_seconds() * 1000,
                            "status_code": response.status_code
                        }
                    }

            return rates

        except requests.exceptions.RequestException as e:
            raise ApiRequestError(f"Network error with ExchangeRate: {e}") from e
        except Exception as e:
            raise ApiRequestError(f"Unexpected error in ExchangeRate client: {e}") from e
