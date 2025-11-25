import logging
from logging.handlers import RotatingFileHandler


def setup_logging():
    logger = logging.getLogger("valutatrade")
    logger.setLevel(logging.INFO)


    # Формат: JSON (для удобства парсинга)
    formatter = logging.Formatter(
        '{"timestamp": "%(asctime)s", "level": "%(levelname)s", '
        '"action": "%(action)s", "user": "%(user)s", "currency": "%(currency)s", '
        '"amount": %(amount)s, "rate": %(rate)s, "base": "%(base)s", '
        '"result": "%(result)s", "error": "%(error)s"}'
    )

    # Ротация: 10 МБ, 5 файлов
    file_handler = RotatingFileHandler(
        "logs/actions.log", maxBytes=10*1024*1024, backupCount=5
    )
    file_handler.setFormatter(formatter)


    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))


    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger


logger = setup_logging()
