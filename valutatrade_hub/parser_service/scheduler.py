import time
import threading
from typing import Callable
from datetime import datetime, timedelta

from valutatrade_hub.logging_config import logger



class RateScheduler:
    """Планировщик периодического обновления курсов."""

    def __init__(self, updater: Callable, interval_minutes: int = 60):
        """
        Args:
            updater: функция/метод для запуска обновления (например, RatesUpdater.run_update)
            interval_minutes: интервал между обновлениями в минутах
        """
        self.updater = updater
        self.interval = timedelta(minutes=interval_minutes)
        self.thread = None
        self.is_running = False

    def start(self):
        """Запускает планировщик в фоновом потоке."""
        if self.is_running:
            logger.warning("Планировщик уже запущен.")
            return

        self.is_running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        logger.info(f"Планировщик запущен. Интервал: {self.interval.total_seconds() / 60} мин.")

    def stop(self):
        """Останавливает планировщик."""
        self.is_running = False
        logger.info("Планировщик остановлен.")

    def _run(self):
        """Основной цикл планировщика."""
        while self.is_running:
            try:
                logger.info("Запуск периодического обновления курсов...")
                self.updater()
                logger.info("Обновление завершено. Ожидание следующего цикла.")
            except Exception as e:
                logger.error(f"Ошибка в планировщике: {e}")

            # Ждём до следующего запуска
            time.sleep(self.interval.total_seconds())

    @staticmethod
    def format_next_run(last_run: datetime, interval: timedelta) -> str:
        """Формирует строку с временем следующего запуска."""
        next_run = last_run + interval
        return next_run.strftime("%Y-%m-%d %H:%M:%S UTC")
