import functools
import logging
from valutatrade_hub.logging_config import logger

def log_action(action_name: str, verbose: bool = False):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            user = kwargs.get("user_id", "unknown")
            currency = kwargs.get("currency_code", "N/A")
            amount = kwargs.get("amount", 0.0)
            rate = kwargs.get("rate", None)
            base = kwargs.get("base", "USD")

            log_data = {
                "action": action_name,
                "user": user,
                "currency": currency,
                "amount": amount,
                "rate": rate,
                "base": base,
                "result": "OK",
                "error": ""
            }

            try:
                result = func(*args, **kwargs)
                if verbose:
                    # Здесь можно добавить состояние кошелька «было→стало»
                    pass
                return result
            except Exception as e:
                log_data["result"] = "ERROR"
                log_data["error"] = str(e)
                raise
            finally:
                logger.info("", extra=log_data)
        return wrapper
    return decorator
