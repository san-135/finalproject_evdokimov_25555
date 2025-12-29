import json
import os
import os
from typing import List, Dict, Any
from datetime import datetime, timezone

from valutatrade_hub.core.currencies import load_currencies_from_rates
from valutatrade_hub.infra.settings import SettingsLoader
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
        """
        Добавляет новые записи в exchange_rates.jsonl в режиме append.

        Каждая запись имеет уникальный ID: <FROM>_<TO>_<ISO-timestamp>
        Запись добавляется как отдельный объект в JSONL-массив.

        Для эффективности используется режим 'a+' (append).
        """
        history_path = SettingsLoader().get_filepath(self.config.HISTORY_FILE_NAME)
        timestamp = datetime.now(timezone.utc).isoformat(
                    timespec='seconds').replace('+00:00', 'Z')

        if not rates:
            logger.info("Нет новых курсов для сохранения в историю.")
            return

        records_to_write = []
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
                "meta": data.get("meta", {})
            }
            records_to_write.append(record)

        with open(history_path, 'a', encoding='utf-8') as f:
            for record in records_to_write:
                json.dump(record, f, ensure_ascii=False)
                f.write('\n')


        logger.info(f"Добавлено {len(records_to_write)} записей в историю курсов: {history_path}")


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
            "last_refresh": datetime.now(timezone.utc).isoformat(
                    timespec='seconds').replace('+00:00', 'Z')
        }
