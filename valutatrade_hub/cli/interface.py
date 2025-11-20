import argparse
from datetime import datetime, timedelta
from typing import Optional
import os

from valutatrade_hub.core.models import User, Portfolio, Wallet
from valutatrade_hub.core.usecases import (
    register_user,
    buy_currency,
    sell_currency
)
from valutatrade_hub.core.utils import load_json, save_json, generate_user_id



# Глобальная переменная для хранения текущей сессии
CURRENT_USER: Optional[User] = None



def load_current_user() -> Optional[User]:
    """Загружает текущего пользователя из сессии."""
    return CURRENT_USER



def save_current_user(user: User):
    """Сохраняет текущего пользователя в сессию."""
    global CURRENT_USER
    CURRENT_USER = user



def register_command(args):
    try:
        register_user(args.username, args.password)
        user_id = generate_user_id()
        print(f"Пользователь '{args.username}' зарегистрирован "
              f"(id={user_id-1}). Войдите: login --username "
              f"{args.username} --password ****")
    except ValueError as e:
        print(e)



def login_command(args):
    users = load_json('data/users.json')
    user_data = next((u for u in users if u['username'] == args.username), None)
    if not user_data:
        print(f"Пользователь '{args.username}' не найден")
        return

    user = User(
        user_id=user_data['user_id'],
        username=user_data['username'],
        hashed_password=user_data['hashed_password'],
        salt=user_data['salt'],
        registration_date=datetime.fromisoformat(user_data['registration_date'])
    )

    if user.verify_password(args.password):
        save_current_user(user)
        print(f"Вы вошли как '{args.username}'")
    else:
        print("Неверный пароль")



def show_portfolio_command(args):
    user = load_current_user()
    if not user:
        print("Сначала выполните login")
        return

    portfolios = load_json('data/portfolios.json')
    portfolio_data = next((p for p in portfolios 
                           if p['user_id'] == user.user_id), None)
    
    if not portfolio_data:
        print("У вас нет портфеля.")
        return
    if 'wallets' not in portfolio_data:
        print("У вас нет кошельков.")
        return

    portfolio = Portfolio(user.user_id)
    for currency, data in portfolio_data['wallets'].items():
        wallet = Wallet(currency, data['balance'])
        portfolio._wallets[currency] = wallet

    base_currency = args.base.upper() if args.base else 'USD'

    print(f"Портфель пользователя '{user.username}' (база: {base_currency}):")
    total_value = 0.0

    for currency, wallet in portfolio.wallets.items():
        rate_key = f"{currency}_{base_currency}"
        rates = load_json('data/rates.json')
        if currency != base_currency:
            rate = rates.get(rate_key, {}).get('rate', 1.0) 
        else: rate = 1.0    # NOQA E701

        value_in_base = wallet.balance * rate
        total_value += value_in_base
        print(f"- {currency}: {wallet.balance:.2f} → "
              f"{value_in_base:.2f} {base_currency}")

    print("---------------------------------")
    print(f"ИТОГО: {total_value:.2f} {base_currency}")




def buy_command(args):
    user = load_current_user()
    if not user:
        print("Сначала выполните login")
        return

    currency = args.currency.upper()
    amount = args.amount

    if amount <= 0:
        print("'amount' должен быть положительным числом")
        return

    try:
        buy_currency(user.user_id, currency, amount)
        portfolios = load_json('data/portfolios.json')
        portfolio_data = next((p for p in portfolios 
                               if p['user_id'] == user.user_id), None)
        
        if currency in portfolio_data['wallets']:
            old_balance = portfolio_data['wallets'][currency]['balance']
        else: old_balance = 0.0     # NOQA E701

        rate_key = f"{currency}_USD"
        rates = load_json('data/rates.json')
        rate = rates.get(rate_key, {}).get('rate', None)
        if rate is None:
            print(f"Не удалось получить курс для {currency} → USD")
            return

        cost = amount * rate

        print(f"Покупка выполнена: {amount:.4f} {currency} по курсу "
              f"{rate:.2f} USD/{currency}")
        print("Изменения в портфеле:")
        print(f"- {currency}: было {old_balance:.4f} → "
              f"стало {old_balance + amount:.4f}")
        print(f"Оценочная стоимость покупки: {cost:.2f} USD")

    except Exception as e:
        print(e)



def sell_command(args):
    user = load_current_user()
    if not user:
        print("Сначала выполните login")
        return

    currency = args.currency.upper()
    amount = args.amount

    if amount <= 0:
        print("'amount' должен быть положительным числом")
        return

    try:
        sell_currency(user.user_id, currency, amount)
        portfolios = load_json('data/portfolios.json')
        portfolio_data = next((p for p in portfolios 
                               if p['user_id'] == user.user_id), None)
        old_balance = portfolio_data['wallets'][currency]['balance']

        rate_key = f"{currency}_USD"
        rates = load_json('data/rates.json')
        rate = rates.get(rate_key, {}).get('rate', None)
        if rate is None:
            print(f"Не удалось получить курс для {currency} → USD")
            return

        revenue = amount * rate

        print(f"Продажа выполнена: {amount:.4f} {currency} по курсу "
              f"{rate:.2f} USD/{currency}")
        
        print("Изменения в портфеле:")

        print(f"- {currency}: было {old_balance:.4f} → "
              f"стало {old_balance - amount:.4f}")
        
        print(f"Оценочная выручка: {revenue:.2f} USD")

    except Exception as e:
        print(e)



def get_rate_command(args):
    from_currency = args.from_curr.upper()
    to_currency = args.to_curr.upper()

    rate_key = f"{from_currency}_{to_currency}"
    rates = load_json('data/rates.json')

    if rate_key in rates:
        updated_at = datetime.fromisoformat(rates[rate_key]['updated_at'])
        if datetime.now() - updated_at > timedelta(minutes=5):
            print("Курс устарел. Попробуйте обновить через Parser Service.")

        rate = rates[rate_key]['rate']
        updated_at = rates[rate_key]['updated_at']
        print(f"Курс {from_currency}→{to_currency}: {rate} (обновлено: {updated_at})")
    else:
        # Попытка получить обратный курс и рассчитать обратный
        reverse_key = f"{to_currency}_{from_currency}"
        if reverse_key in rates:
            reverse_rate = rates[reverse_key]['rate']
            rate = 1 / reverse_rate if reverse_rate != 0 else 0
            updated_at = rates[reverse_key]['updated_at']
            print(f"Курс {from_currency}→{to_currency}: {rate:.6f} "
                  f"(рассчитано по обратному курсу, обновлено: {updated_at})")
        else:
            print(f"Курс {from_currency}→{to_currency} недоступен. "
                  f"Повторите попытку позже.")




def main():
    """
    Основная функция CLI-интерфейса.
    Инициализирует парсер команд и обрабатывает ввод пользователя.
    """
    # Проверяем и создаём папку data/, если её нет
    data_dir = "data"
    required_files = {
        "data/users.json": [],
        "data/portfolios.json": [],
        "data/rates.json": {}
    }

    if not os.path.exists(data_dir):
        print(f"Папка '{data_dir}' не найдена. Создаём...")
        os.makedirs(data_dir)
        print(f"Папка '{data_dir}' создана.")
    
    # Дополнительно проверяем/создаём необходимые файлы с базовой структурой
    for filepath, default_content in required_files.items():
        if not os.path.exists(filepath):
            print(f"Файл '{filepath}' не найден. Создаём с базовой структурой...")
            save_json(default_content, filepath)
            print(f"Файл '{filepath}' создан.")

    parser = argparse.ArgumentParser(
        description="ValutaTrade Hub — система управления криптовалютным портфелем",
        # usage="main.py [команда] [аргументы]"
    )
    subparsers = parser.add_subparsers(
        dest="command",
        title="Доступные команды",
        help="Выберите команду для выполнения"
    )

    # Команда: register
    register_parser = subparsers.add_parser(
        "register", 
        help="Зарегистрировать нового пользователя"
        )
    register_parser.add_argument(
        "--username", 
        type=str, 
        required=True, 
        help="Имя пользователя"
        )
    register_parser.add_argument(
        "--password", 
        type=str, 
        required=True, 
        help="Пароль (минимум 4 символа)"
        )

    # Команда: login
    login_parser = subparsers.add_parser("login", help="Войти в систему")
    login_parser.add_argument(
        "--username", 
        type=str, 
        required=True, 
        help="Имя пользователя"
        )
    login_parser.add_argument(
        "--password", 
        type=str, 
        required=True, 
        help="Пароль"
        )

    # Команда: show-portfolio
    portfolio_parser = subparsers.add_parser(
        "show-portfolio", 
        help="Показать портфель пользователя"
        )
    portfolio_parser.add_argument(
        "--base", 
        type=str, 
        default="USD", 
        help="Валюта для конвертации (по умолчанию: USD)"
    )

    # Команда: buy
    buy_parser = subparsers.add_parser("buy", help="Купить валюту")
    buy_parser.add_argument(
        "--currency", 
        type=str, 
        required=True, 
        help="Код валюты (например, BTC)"
        )
    buy_parser.add_argument(
        "--amount", 
        type=float, 
        required=True, 
        help="Количество для покупки"
        )

    # Команда: sell
    sell_parser = subparsers.add_parser("sell", help="Продать валюту")
    sell_parser.add_argument(
        "--currency", 
        type=str, 
        required=True, 
        help="Код валюты (например, USD)"
        )
    sell_parser.add_argument(
        "--amount", 
        type=float, 
        required=True, 
        help="Количество для продажи"
        )

    # Команда: get-rate
    rate_parser = subparsers.add_parser("get-rate", help="Получить текущий курс валюты")
    rate_parser.add_argument(
        "--from", 
        type=str, 
        required=True, 
        dest="from_curr", 
        help="Исходная валюта"
        )
    rate_parser.add_argument(
        "--to", 
        type=str, 
        required=True, 
        dest="to_curr", 
        help="Целевая валюта"
        )

    # -------------------------------------

    print("\n\nValutaTrade Hub CLI. Введите команду или -h для списка команд.")
    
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

            # Выполняем команду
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
            else:
                print(f"Неизвестная команда: {parsed_args.command}. "
                      f"Используйте -h для списка команд.")


        except KeyboardInterrupt:
            print("\nДо свидания!")
            break
        except EOFError:
            break
