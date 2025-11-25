import argparse
from datetime import datetime, timedelta
from typing import Optional
import os

from valutatrade_hub.core.models import User
from valutatrade_hub.core.currencies import get_currency
from valutatrade_hub.core.exceptions import (
    InsufficientFundsError,
    CurrencyNotFoundError,
    ApiRequestError
)
from valutatrade_hub.core.usecases import (
    register_user,
    login_user,  # вместо прямого чтения users.json
    get_portfolio_total_value,
    buy_currency,
    sell_currency,
    get_rate
)
from valutatrade_hub.infra.settings import SettingsLoader
from valutatrade_hub.infra.database import DatabaseManager
from valutatrade_hub.decorators import log_action
from valutatrade_hub.logging_config import logger

# Глобальная переменная для текущей сессии
CURRENT_USER: Optional[User] = None


def register_command(args):
    try:
        register_user(args.username, args.password)
        print(f"Пользователь '{args.username}' успешно зарегистрирован.")
    except ValueError as e:
        print(f"Ошибка регистрации: {e}")
    except Exception as e:
        print(f"Неожиданная ошибка: {e}")



def login_command(args):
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
    if not CURRENT_USER:
        print("Сначала войдите в систему (login).")
        return

    try:
        base_currency = args.base.upper()
        total = get_portfolio_total_value(CURRENT_USER.user_id, base_currency)
        print(f"\nПортфель пользователя {CURRENT_USER.username} (в {base_currency}):")
        print(f"Общий баланс: {total:.2f} {base_currency}")
    except CurrencyNotFoundError as e:
        print(f"{e}. Проверьте, что валюта {base_currency} поддерживается.")
    except Exception as e:
        print(f"Ошибка при отображении портфеля: {e}")



@log_action("BUY", verbose=True)
def buy_command(args):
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
        print(f"Куплено {amount:.4f} {currency}.")
    except InsufficientFundsError as e:
        print(e)
    except CurrencyNotFoundError as e:
        print(f"{e}. Используйте 'get-rate --help' для списка поддерживаемых валют.")
    except ApiRequestError as e:
        print(f"{e}. Попробуйте повторить позже или проверьте сеть.")
    except Exception as e:
        print(f"Неожиданная ошибка: {e}")



@log_action("SELL", verbose=True)
def sell_command(args):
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
        print(f"Продано {amount:.4f} {currency}.")
    except InsufficientFundsError as e:
        print(e)
    except CurrencyNotFoundError as e:
        print(f"{e}. Используйте 'get-rate --help' для списка поддерживаемых валют.")
    except ApiRequestError as e:
        print(f"{e}. Попробуйте повторить позже или проверить сеть.")
    except Exception as e:
        print(f"Неожиданная ошибка: {e}")



def get_rate_command(args):
    from_currency = args.from_curr.upper()
    to_currency = args.to_curr.upper()

    try:
        rate_data = get_rate(from_currency, to_currency)
        updated_at = rate_data["updated_at"]
        rate = rate_data["rate"]
        print(f"Курс {from_currency}→{to_currency}: {rate:.6f} (обновлено: {updated_at})")
    except CurrencyNotFoundError as e:
        print(f"{e}. Проверьте коды валют.")
    except ApiRequestError as e:
        print(f"{e}. Попробуйте повторить запрос позже или проверить подключение к сети.")
    except Exception as e:
        print(f"Неожиданная ошибка: {e}")



def main():
    """
    Основная функция CLI-интерфейса.
    Инициализирует парсер команд и обрабатывает ввод пользователя.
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
    register_parser = subparsers.add_parser("register", help="Зарегистрировать нового пользователя")
    register_parser.add_argument("--username", type=str, required=True, help="Имя пользователя")
    register_parser.add_argument("--password", type=str, required=True, help="Пароль (минимум 4 символа)")

    # Команда: login
    login_parser = subparsers.add_parser("login", help="Войти в систему")
    login_parser.add_argument("--username", type=str, required=True, help="Имя пользователя")
    login_parser.add_argument("--password", type=str, required=True, help="Пароль")

    # Команда: show-portfolio
    portfolio_parser = subparsers.add_parser("show-portfolio", help="Показать портфель пользователя")
    portfolio_parser.add_argument(
        "--base", type=str, default="USD", help="Валюта для конвертации (по умолчанию: USD)"
    )

    # Команда: buy
    buy_parser = subparsers.add_parser("buy", help="Купить валюту")
    buy_parser.add_argument("--currency", type=str, required=True, help="Код валюты (например, BTC)")
    buy_parser.add_argument("--amount", type=float, required=True, help="Количество для покупки")

    # Команда: sell
    sell_parser = subparsers.add_parser("sell", help="Продать валюту")
    sell_parser.add_argument("--currency", type=str, required=True, help="Код валюты")
    sell_parser.add_argument("--amount", type=float, required=True, help="Количество для продажи")

    # Команда: get-rate
    rate_parser = subparsers.add_parser("get-rate", help="Получить текущий курс валюты")
    rate_parser.add_argument("--from", type=str, required=True, dest="from_currency", help="Исходная валюта")
    rate_parser.add_argument("--to", type=str, required=True, dest="to_currency", help="Целевая валюта")

    # Команда: help
    help_parser = subparsers.add_parser("help", help="Показать список команд и их описание")
    help_parser.add_argument(
        "subcommand",
        nargs="?",
        default=None,
        help="Конкретная команда для показа справки (опционально)"
    )

    # Команда: exit
    exit_parser = subparsers.add_parser("exit", help="Выйти из системы")


    print("ValutaTrade Hub CLI. Введите команду или help для списка команд.")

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
            if parsed_args.command == "register":
                register_command(parsed_args)
            elif parsed_args.command == "login":
                login_command(parsed_args)
            elif parsed_args.command == "show-portfolio":
                show_portfolio_command(parsed_args)
            elif parsed_args.command == "buy":
                buy_command(parsed_args)
            elif parsed_args.command == "sell":
                sell_command(parsed_args)
            elif parsed_args.command == "get-rate":
                get_rate_command(parsed_args)
            elif parsed_args.command == "help":
                if hasattr(parsed_args, 'command') and parsed_args.command == "help":
                    if parsed_args.subcommand:  # если указана подкоманда
                        # Выводим справку по конкретной команде
                        parser.parse_args([parsed_args.subcommand, "--help"])
                    else:
                        # Общая справка
                        parser.print_help()
                else:
                    parser.print_help()
            else:
                print(f"Неизвестная команда: {parsed_args.command}. "
                      f"Используйте help для списка команд.")


        except KeyboardInterrupt:
            print("\nДо свидания!")
            break
        except EOFError:
            break
        except Exception as e:
            print(f"Неожиданная ошибка: {e}")



