import os
import logging
from logging.handlers import RotatingFileHandler


def setup_logging():
    # Создаём папку logs/, если её нет
    log_dir = "logs"
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)  # Рекурсивно создаёт директорию


    logger = logging.getLogger("ValutaTradeHub")
    logger.setLevel(logging.INFO)

    # Файл лога
    log_file = os.path.join(log_dir, "actions.log")

    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=10 * 1024 * 1024,  # 10 МБ
        backupCount=5,
        encoding="utf-8"
    )
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"
    ))

    logger.addHandler(file_handler)
    return logger


logger = setup_logging()
