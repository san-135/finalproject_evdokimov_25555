"""
CLI-интерфейс для ValutaTrade Hub — системы управления криптовалютным портфелем.


Содержит парсер команд, обработчики действий пользователя и точку входа main().
"""

import argparse
from typing import Optional
import os

from valutatrade_hub.core.currencies import load_currencies_from_rates
from valutatrade_hub.core.models import User
from valutatrade_hub.core.exceptions import (
    InsufficientFundsError,
    CurrencyNotFoundError,
    ApiRequestError
)
from valutatrade_hub.core.usecases import (
    add_currency_to_portfolio,
    get_portfolio,
    register_user,
    login_user,  # вместо прямого чтения users.json
    buy_currency,
    sell_currency,
    get_rate
)
from valutatrade_hub.infra.settings import SettingsLoader
from valutatrade_hub.infra.database import DatabaseManager
from valutatrade_hub.decorators import log_action
from valutatrade_hub.parser_service.config import ParserConfig


# Глобальная переменная для текущей сессии
CURRENT_USER: Optional[User] = None

config = ParserConfig()


def register_command(args):
    """Обрабатывает команду 'register': регистрирует нового пользователя.

    Args:
        args: Namespace с атрибутами `username` и `password` из argparse.

    Raises:
        ValueError: если логин/пароль не соответствуют требованиям валидации.
        Exception: любые непредвиденные ошибки (выводятся пользователю).
    """
    try:
        register_user(args.username, args.password)
        print(f"Пользователь '{args.username}' успешно зарегистрирован.")
    except ValueError as e:
        print(f"Ошибка регистрации: {e}")
    except Exception as e:
        print(f"Неожиданная ошибка: {e}")



def login_command(args):
    """Обрабатывает команду 'login': авторизует пользователя в системе.

    Args:
        args: Namespace с атрибутами `username` и `password` из argparse.

    Notes:
        При успешной авторизации сохраняет пользователя в CURRENT_USER.
    """
    try:
        user = login_user(args.username, args.password)
        if user:
            global CURRENT_USER
            CURRENT_USER = user
            print(f"Добро пожаловать, {user.username}!")
        else:
            print("Неверное имя пользователя или пароль.")
    except Exception as e:
        print(f"Ошибка входа: {e}")



def show_portfolio_command(args):
    """Отображает текущий портфель пользователя в заданной валюте.

    Args:
        args: Namespace с атрибутом `base` (валюта конвертации, по умолчанию 'USD').

    Raises:
        CurrencyNotFoundError: если указанная валюта не поддерживается.
        Exception: любые другие ошибки (выводятся пользователю).
    """
    if not CURRENT_USER:
        print("Сначала войдите в систему (login).")
        return

    try:
        portfolio = get_portfolio(CURRENT_USER.user_id)
        total = portfolio.get_total_value()
        base_currency = SettingsLoader()._settings["default_base_currency"]
        
        print(f"\nПортфель пользователя {CURRENT_USER.username} (база: {base_currency}):")
        
        # Получаем актуальные курсы
        rates = DatabaseManager().load("rates.json", default={})
        
        # Перебираем все кошельки в портфеле
        for currency, wallet in portfolio.wallets.items():
            balance = wallet.balance
            
            # Получаем актуальный курс
            rate_key = f"{currency}_{base_currency}"
            if rate_key in rates['pairs']:
                rate = rates['pairs'][rate_key]['rate']
            else:
                rate = 1.0  # Если курс не найден, используем 1:1
            
            # Конвертируем баланс в базовую валюту
            in_base = balance / rate
            print(f" - {currency}: {balance}  → {in_base:.2f} {base_currency}")
        
        print("-" * 30)
        print(f"ИТОГО: {total:.2f} {base_currency}")
    
    except Exception as e:
        print(f"Ошибка при отображении портфеля: {e}")


def add_currency_command(args):
    if not CURRENT_USER:
        print("Сначала войдите в систему (login).")
        return

    try:
        add_currency_to_portfolio(
            CURRENT_USER.user_id, 
            args.currency.upper(), 
            args.amount
        )
        print(f"Валюта {args.currency} успешно добавлена с балансом {args.amount}.")
    except ValueError as e:
        print(f"Ошибка: {str(e)}")
    except Exception as e:
        print(f"Произошла ошибка: {str(e)}")


@log_action("BUY", verbose=True)
def buy_command(args):
    """Обрабатывает команду 'buy': покупает указанную валюту.

    Args:
        args: Namespace с атрибутами `currency` и `amount`.

    Raises:
        InsufficientFundsError: недостаточно средств для покупки.
        CurrencyNotFoundError: валюта не найдена/не поддерживается.
        ApiRequestError: ошибка при запросе к API курсов.
        Exception: любые другие ошибки.
    """
    if not CURRENT_USER:
        print("Сначала войдите в систему (login).")
        return

    currency = args.currency.upper()
    amount = args.amount

    if amount <= 0:
        print("'amount' должен быть положительным числом.")
        return

    try:
        buy_currency(CURRENT_USER.user_id, currency, amount)
        print(f"Куплено {amount} {currency}.")
    except InsufficientFundsError as e:
        print(e)
    except CurrencyNotFoundError as e:
        print(f"{e}. Используйте 'show-rates' для списка поддерживаемых валют.")
    except ApiRequestError as e:
        print(f"{e}. Попробуйте повторить позже или проверьте сеть.")
    except Exception as e:
        print(f"Неожиданная ошибка: {e}")



@log_action("SELL", verbose=True)
def sell_command(args):
    """Обрабатывает команду 'sell': продаёт указанную валюту.

    Args:
        args: Namespace с атрибутами `currency` и `amount`.

    Raises:
        InsufficientFundsError: недостаточно валюты для продажи.
        CurrencyNotFoundError: валюта не найдена/не поддерживается.
        ApiRequestError: ошибка при запросе к API курсов.
        Exception: любые другие ошибки.
    """
    if not CURRENT_USER:
        print("Сначала войдите в систему (login).")
        return

    currency = args.currency.upper()
    amount = args.amount

    if amount <= 0:
        print("'amount' должен быть положительным числом.")
        return

    try:
        sell_currency(CURRENT_USER.user_id, currency, amount)
    except InsufficientFundsError as e:
        print(e)
    except CurrencyNotFoundError as e:
        print(f"{e}. Используйте 'get-rate --help' для списка поддерживаемых валют.")
    except ApiRequestError as e:
        print(f"{e}. Попробуйте повторить позже или проверить сеть.")
    except Exception as e:
        print(f"Неожиданная ошибка: {e}")



def get_rate_command(args):
    """Обрабатывает команду 'get-rate': получает текущий курс валюты.

    Args:
        args: Namespace с атрибутами `from_curr` и `to_curr`, 
                default: settings["default_base_currency"]

    Raises:
        CurrencyNotFoundError: одна из валют не поддерживается.
        ApiRequestError: ошибка при запросе к API курсов.
        Exception: любые другие ошибки.
    """
    from_currency = args.from_curr.upper()
    to_currency = args.to_curr.upper()

    try:
        rate_data = get_rate(from_currency, to_currency)
        updated_at = rate_data["updated_at"]
        rate = rate_data["rate"]
        print(f"Курс {from_currency}→{to_currency}: " \
              f"{rate:.6f} (обновлено: {updated_at})")
    except CurrencyNotFoundError as e:
        print(f"{e}. Проверьте коды валют.")
    except ApiRequestError as e:
        print(f"{e}. \nПопробуйте повторить запрос позже " \
              f"или проверить подключение к сети.")
    except Exception as e:
        print(f"Неожиданная ошибка: {e}")



def update_rates_command(args: argparse.Namespace) -> None:
    """Обрабатывает команду update-rates."""

    from valutatrade_hub.parser_service.api_clients import (
        CoinGeckoClient, 
        ExchangeRateApiClient
    )
    from valutatrade_hub.parser_service.updater import RatesUpdater


    clients = [
        CoinGeckoClient(config),
        ExchangeRateApiClient(config)
    ]
    updater = RatesUpdater(clients, config)

    try:
        result = updater.run_update(source=args.source)
        print(f"Update successful. Total rates updated: {len(result['pairs'])}.")
        print(f"Last refresh: {result['last_refresh']}")
    except Exception as e:
        print(f"Update failed: {e}")


def show_rates_command(args: argparse.Namespace) -> None:
    """Обрабатывает команду show-rates."""
    from valutatrade_hub.parser_service.storage import load_json

    data = load_json(config.RATES_FILE_PATH)

    if not data or not data.get("pairs"):
        print("Локальный кеш курсов пуст. Выполните 'update-rates', чтобы загрузить данные.")
        return

    pairs = data["pairs"]
    base = args.base.upper() if args.base else config.BASE_CURRENCY
    filtered = {}

    # Фильтрация по валюте
    if args.currency:
        currency = args.currency.upper()
        for pair in pairs:
            if currency in pair:
                filtered[pair] = pairs[pair]
    else:
        filtered = pairs

    # Фильтрация по базе
    if base:
        filtered = {k: v for k, v in filtered.items() if base in k}

    # Сортировка и ограничение по --top
    sorted_items = sorted(
        filtered.items(),
        key=lambda x: x[1]["rate"],
        reverse=True
    )
    if args.top:
        sorted_items = sorted_items[:args.top]

    # Вывод
    print(f"Rates from cache (updated at {data['last_refresh']}):")
    for pair, info in sorted_items:
        print(f"- {pair}: {info['rate']:.6f} ({info['source']})")




def main():
    """Основная функция CLI-интерфейса.

    Инициализирует парсер команд, настраивает окружение и запускает интерактивный цикл
    для приёма и обработки команд пользователя.

    Steps:
        1. Загружает настройки и инициализирует DatabaseManager.
        2. Проверяет/создаёт директорию data/ и базовые файлы.
        3. Настраивает argparse с подкомандами (register, login и др.).
        4. Запускает цикл ввода, парсинга и выполнения команд.
        5. Обрабатывает прерывания (KeyboardInterrupt, EOFError).

    Notes:
        - Для выхода можно ввести: 'exit', 'quit' или 'q'.
        - Справка доступна через: help, -h или --help.
    """
    # Инициализация данных через DatabaseManager и SettingsLoader
    settings = SettingsLoader()
    data_dir = settings.get("data_dir", "data")
    db = DatabaseManager()

    # Проверка и создание директории data/
    if not os.path.exists(data_dir):
        print(f"Папка '{data_dir}' не найдена. Создаём...")
        os.makedirs(data_dir)
        print(f"Папка '{data_dir}' создана.")

    # Создание базовых файлов, если их нет
    settings.load()
    required_files = {
        "users.json": [],
        "portfolios.json": [],
        "rates.json": {}
    }
    for filename, default_content in required_files.items():
        if db.load(filename) is None:
            print(f"Файл '{filename}' не найден. Создаём с базовой структурой...")
            db.save(default_content, filename)
            print(f"Файл '{filename}' создан.")
    
    # Автоматическая синхронизация курсов валют
    if settings.get("parser_enabled", True):
        from valutatrade_hub.parser_service.api_clients import (
        CoinGeckoClient, 
        ExchangeRateApiClient
        )
        from valutatrade_hub.parser_service.updater import RatesUpdater
        from valutatrade_hub.parser_service.scheduler import RateScheduler

        print("Загружаем курсы валют...")
        clients = [CoinGeckoClient(config), ExchangeRateApiClient(config)]
        updater = RatesUpdater(clients, config)

        # Запуск планировщика 
        scheduler = RateScheduler(
            updater.run_update, 
            interval_minutes=settings.get("parser_interval_minutes", 30)
        )
        scheduler.start()
        updater.run_update()


    # Настройка парсера команд
    parser = argparse.ArgumentParser(
        description="ValutaTrade Hub — система управления криптовалютным портфелем"
    )
    subparsers = parser.add_subparsers(
        dest="command",
        title="Доступные команды",
        help="Выберите команду для выполнения"
    )


    # Команда: register
    register_parser = subparsers.add_parser(
        "register", help="Зарегистрировать нового пользователя"
    )
    register_parser.add_argument(
        "--username", type=str, required=True, help="Имя пользователя"
    )
    register_parser.add_argument(
        "--password", type=str, required=True, help="Пароль (минимум 4 символа)"
    )

    # Команда: login
    login_parser = subparsers.add_parser("login", help="Войти в систему")
    login_parser.add_argument(
        "--username", type=str, required=True, help="Имя пользователя"
    )
    login_parser.add_argument(
        "--password", type=str, required=True, help="Пароль"
    )

    # Команда: show-portfolio
    portfolio_parser = subparsers.add_parser(
        "show-portfolio", help="Показать портфель пользователя"
    )
    portfolio_parser.add_argument(
        "--base", type=str, default="USD", 
        help="Валюта для конвертации (по умолчанию: USD)"
    )

    # команда add-currency
    add_currency_parser = subparsers.add_parser(
        "add-currency", 
        help="Добавить валюту в портфель с начальным балансом"
    )
    add_currency_parser.add_argument(
        "--currency", 
        type=str, 
        required=True, 
        help="Код валюты (например, BTC, USD)"
    )
    add_currency_parser.add_argument(
        "--amount", 
        type=float, 
        required=True, 
        help="Начальный баланс валюты"
    )
    add_currency_parser.set_defaults(func=add_currency_command)

    # Команда: buy
    buy_parser = subparsers.add_parser("buy", help="Купить валюту")
    buy_parser.add_argument(
        "--currency", type=str, required=True, help="Код валюты (например, BTC)"
    )
    buy_parser.add_argument(
        "--amount", type=float, required=True, help="Количество для покупки"
    )

    # Команда: sell
    sell_parser = subparsers.add_parser("sell", help="Продать валюту")
    sell_parser.add_argument(
        "--currency", type=str, required=True, help="Код валюты"
    )
    sell_parser.add_argument(
        "--amount", type=float, required=True, help="Количество для продажи"
    )

    # Команда: get-rate
    rate_parser = subparsers.add_parser(
        "get-rate", help="Получить текущий курс валюты"
    )
    rate_parser.add_argument(
        "--from", type=str, required=True, dest="from_curr", help="Исходная валюта"
    )
    rate_parser.add_argument(
        "--to", type=str, required=True, dest="to_curr", help="Целевая валюта"
    )

    # Команда update-rates
    update_rates_parser = subparsers.add_parser(
        "update-rates", help="Обновить курсы валют из API"
    )
    update_rates_parser.add_argument(
        "--source", type=str, choices=["coingecko", "exchangerate"],
        help="Источник для обновления (по умолчанию — все)"
    )
    update_rates_parser.set_defaults(func=update_rates_command)

    # Команда show-rates
    show_rates_parser = subparsers.add_parser(
        "show-rates", help="Показать актуальные курсы из локального кеша"
    )
    show_rates_parser.add_argument(
        "--currency", type=str, help="Фильтр по валюте (например, BTC)"
    )
    show_rates_parser.add_argument(
        "--top", type=int, help="Показать N самых дорогих пар"
    )
    show_rates_parser.add_argument(
        "--base", type=str, 
        help=f"Базовая валюта для фильтрации (по умолчанию: {config.BASE_CURRENCY})"
    )
    show_rates_parser.set_defaults(func=show_rates_command)

    # Команда: help
    help_parser = subparsers.add_parser(
        "help", help="Показать список команд и их описание"
    )
    help_parser.add_argument(
        "subcommand",
        nargs="?",
        default=None,
        help="Конкретная команда для показа справки (опционально)"
    )

    # Команда: exit
    subparsers.add_parser("exit", help="Выйти из системы")




    print("------- ValutaTrade Hub CLI ------- \n" \
          "Введите команду или help для списка команд.")

    while True:
        try:
            # Считываем ввод пользователя
            user_input = input("\n> ").strip()
            if not user_input:
                continue

            # Разбиваем ввод на аргументы
            args = user_input.split()
            
            # Обрабатываем команду exit
            match args[0]:
                case "exit" | "quit" | "q":
                    print("До свидания!")
                    break

            # Парсим аргументы
            try:
                parsed_args = parser.parse_args(args)
            except SystemExit:
                # argparse выводит ошибку и вызывает sys.exit() - перехватываем
                continue

            # Выполнение команды
            match parsed_args.command:
                case "register":
                    register_command(parsed_args)
                case "login":
                    login_command(parsed_args)
                case "show-portfolio":
                    show_portfolio_command(parsed_args)
                case "buy":
                    buy_command(parsed_args)
                case "sell":
                    sell_command(parsed_args)
                case "add-currency":
                    add_currency_command(parsed_args)
                case "get-rate":
                    get_rate_command(parsed_args)
                case "update-rates":
                    update_rates_command(parsed_args)
                case "show-rates":
                    show_rates_command(parsed_args)
                case "help":
                    if parsed_args.subcommand:  # если указана подкоманда
                        # Выводим справку по конкретной команде
                        try:
                            parser.parse_args([parsed_args.subcommand, "--help"])
                        except SystemExit:
                            # argparse выводит ошибку и вызывает sys.exit() - перехватываем
                            continue
                    else:
                        # Общая справка
                        parser.print_help()
                case _:
                    print(f"Неизвестная команда: {parsed_args.command}. "
                          f"Используйте help для списка команд.")


        except KeyboardInterrupt:
            print("\nДо свидания!")
            break
        except EOFError:
            break
        except Exception as e:
            print(f"Неожиданная ошибка: {e}")



