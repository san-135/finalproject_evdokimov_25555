from typing import List, Dict, Any
from datetime import datetime

from valutatrade_hub.core.currencies import load_currencies_from_rates
from valutatrade_hub.parser_service.api_clients import BaseApiClient
from valutatrade_hub.parser_service.config import ParserConfig
from valutatrade_hub.logging_config import logger
from valutatrade_hub.core.exceptions import ApiRequestError
from valutatrade_hub.infra.database import DatabaseManager
DbManager = DatabaseManager()



class RatesUpdater:
    """Координатор процесса обновления курсов валют.

    Опрашивает API-клиенты, объединяет данные, сохраняет в файлы.
    """

    def __init__(self, clients: List[BaseApiClient], config: ParserConfig):
        """
        Args:
            clients: список реализаций BaseApiClient (CoinGeckoClient, ExchangeRateApiClient)
            config: экземпляр ParserConfig с настройками
        """
        self.clients = clients
        self.config = config

    def run_update(self, source: str = None) -> Dict[str, Any]:
        """Запускает обновление курсов.

        Args:
            source: фильтр по источнику ('coingecko', 'exchangerate') или None (все)

        Returns:
            Словарь с итоговыми данными для rates.json
        """
        logger.info("Starting rates update...")


        all_rates = {}
        errors = []

        for client in self.clients:
            client_name = client.__class__.__name__.replace("Client", "").lower()

            # Пропускаем клиент, если задан фильтр source
            if source and source != client_name:
                continue

            try:
                logger.info(f"Fetching from {client_name}...")
                rates = client.fetch_rates()
                all_rates.update(rates)
                logger.info(f"{client_name}: OK ({len(rates)} rates)")
            except ApiRequestError as e:
                error_msg = f"{client_name}: ERROR - {e}"
                logger.error(error_msg)
                errors.append(error_msg)
            except Exception as e:
                error_msg = f"{client_name}: UNEXPECTED ERROR - {e}"
                logger.error(error_msg)
                errors.append(error_msg)


        # Сохраняем историю (exchange_rates.json)
        self._save_history(all_rates)

        # Формируем итоговый кэш (rates.json)
        result = self._format_rates_cache(all_rates)
        DbManager.save(result, self.config.RATES_FILE_NAME)

        load_currencies_from_rates()
        
        # Логируем итог
        total_updated = len(result["pairs"])
        if errors:
            logger.warning("Update completed with errors. Check logs for details.")
            logger.debug(f"Errors: {errors}")
        else:
            logger.info(f"Update successful. Total rates updated: {total_updated}.")


        return result

    def _save_history(self, rates: Dict[str, Dict]) -> None:
        """Добавляет новые записи в exchange_rates.json.


        Каждая запись имеет уникальный ID: <FROM>_<TO>_<ISO-timestamp>
        """
        history = DbManager.load(self.config.HISTORY_FILE_PATH)
        timestamp = datetime.utcnow().isoformat() + "Z"

        for pair, data in rates.items():
            from_curr, to_curr = pair.split("_")
            record_id = f"{from_curr}_{to_curr}_{timestamp}"


            record = {
                "id": record_id,
                "from_currency": from_curr,
                "to_currency": to_curr,
                "rate": data["rate"],
                "timestamp": timestamp,
                "source": data["source"],
                "meta": data["meta"]
            }
            history[record_id] = record

        DbManager.save(history, self.config.HISTORY_FILE_PATH)


    def _format_rates_cache(self, rates: Dict[str, Dict]) -> Dict[str, Any]:
        """Формирует структуру rates.json для Core Service.

        {
          "pairs": {
            "BTC_USD": {"rate": ..., "updated_at": ..., "source": ...},
            ...
          },
          "last_refresh": "..."
        }
        """
        pairs = {}
        for pair, data in rates.items():
            pairs[pair] = {
                "rate": data["rate"],
                "updated_at": data["timestamp"],
                "source": data["source"]
            }

        return {
            "pairs": pairs,
            "last_refresh": datetime.utcnow().isoformat() + "Z"
        }
