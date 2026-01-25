import os
import json
import requests
import logging
import time
import numpy as np
import pandas as pd
from datetime import datetime
from typing import List, Dict, Any, cast
from dotenv import load_dotenv

logger = logging.getLogger()


def get_greeting(input_datetime_str: str) -> str:
    """Возвращает приветствие в зависимости от времени суток.
    Определяет часть суток по часу переданной даты и возвращает
    соответствующее приветствие на русском языке."""

    try:
        input_dt = datetime.strptime(input_datetime_str.strip(), "%Y-%m-%d %H:%M:%S")
        hour = input_dt.hour

        if 5 <= hour < 11:
            return "Доброе утро"
        elif 11 <= hour < 17:
            return "Добрый день"
        elif 17 <= hour < 23:
            return "Добрый вечер"
        else:
            return "Доброй ночи"
    except ValueError:
        return "Добрый день"


def get_transactions_xlsx(file_path: str) -> List[Dict[str, Any]]:
    """Читает транзакции из Excel файла и преобразует их в список словарей.
    Функция загружает данные из Excel файла (.xlsx или .xls), преобразует
    их в список словарей и заменяет NaN значения на None для корректной
    обработки в Python"""

    if not os.path.exists(file_path):
        logger.error(f"Ошибка: Файл '{file_path}' не найден")
        return []

    try:
        # Читаем данные из Excel файла
        df = pd.read_excel(file_path)
        df = df.replace({np.nan: None})
        cards_data: List[Dict[str, Any]] = cast(List[Dict[str, Any]], df.to_dict(orient="records"))
        return cards_data

    except Exception as e:
        logger.error(f"Ошибка при чтении файла: {e}")
        return []


def get_cards(cards_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Обрабатывает данные по картам: расходы и расчет кешбэка.
    Обрабатывает список транзакций, группирует их по последним 4 цифрам
    номера карты, рассчитывает общие расходы и кешбэк (1% от расходов)."""

    cards_info: Dict[str, Dict[str, float]] = {}

    for transaction in cards_data:
        card_number = transaction.get("Номер карты")
        if not card_number:
            continue

        amount = transaction.get("Сумма операции")
        if amount is None:
            continue

        try:
            amount_float = float(amount)
            if amount_float >= 0:
                continue
        except (ValueError, TypeError):
            continue

        card_str = str(card_number)
        digits_only = "".join(filter(lambda x: x.isdigit(), card_str))

        # Проверяем, что есть хотя бы 4 цифры
        if len(digits_only) < 4:
            continue

        last_digits = digits_only[-4:]

        # Вычисляем сумму расходов (абсолютное значение)
        spent_amount = abs(amount_float)

        # Добавляем или обновляем данные по карте
        if last_digits in cards_info:
            cards_info[last_digits]["total_spent"] += spent_amount
        else:
            cards_info[last_digits] = {"total_spent": spent_amount}

        # Формируем финальный результат
    result: List[Dict[str, Any]] = []

    for last_digits, info in cards_info.items():
        total_spent = info["total_spent"]
        cashback = total_spent * 0.01  # 1% кешбэк

        result.append(
            {"last_digits": last_digits, "total_spent": round(total_spent, 2), "cashback": round(cashback, 2)}
        )

    # Сортируем по убыванию total_spent
    result.sort(key=lambda x: x["total_spent"], reverse=True)

    return result


def get_top_transactions(cards_data: List[Dict[str, Any]], top_n: int = 5) -> List[Dict[str, Any]]:
    """Возвращает топ-5 транзакций по сумме платежа (по модулю).
    Фильтрует транзакции, исключая неудачные (FAILED) и доходы
    (положительные суммы), извлекает последние 4 цифры номера карты
    и возвращает отформатированный список самых крупных расходов."""

    card_transactions: List[Dict[str, Any]] = []

    for transaction in cards_data:
        card_number = transaction.get("Номер карты")
        amount = transaction.get("Сумма операции")
        status = transaction.get("Статус")

        if not card_number or amount is None:
            continue

        if status and str(status).upper() == "FAILED":
            continue

        # Преобразуем сумму в число
        try:
            amount_float = float(amount)
        except (ValueError, TypeError):
            continue

        if amount_float >= 0:
            continue

        card_str = str(card_number)
        digits_only = "".join(filter(lambda x: x.isdigit(), card_str))

        if len(digits_only) >= 4:
            last_four = digits_only[-4:]
        else:
            last_four = digits_only

        # Создаем копию транзакции с последними 4 цифрами карты
        transaction_copy = transaction.copy()

        transaction_copy["card_last_four"] = last_four
        card_transactions.append(transaction_copy)

        # Сортируем по абсолютной сумме операции (по убыванию)
    sorted_transactions = sorted(card_transactions, key=lambda x: abs(x["Сумма операции"]), reverse=True)[:top_n]

    # Форматируем вывод
    formatted_transactions: List[Dict[str, Any]] = []
    for t in sorted_transactions:
        formatted_transactions.append(
            {
                "date": t["Дата операции"].split()[0],  # Берем только дату
                "amount": t["Сумма операции"],
                "category": t["Категория"],
                "description": t["Описание"],
                "cart": t["Номер карты"],
            }
        )

    return formatted_transactions


def get_currency_rates() -> List[Dict[str, Any]]:
    """Получает текущие курсы валют USD и EUR к RUB через API exchangerates.
    Использует apilayer API для получения актуальных курсов валют.
    Настройки пользователя (список интересующих валют) загружаются из
    JSON файла пользовательских настроек."""

    load_dotenv()

    api_key = os.getenv("API_KEY")  # Ключ API из переменной окружения

    file_path = "C:/Users/konev/PycharmProjects/Project_one_coursework/user_settings.json"
    with open(file_path, "r", encoding="utf-8") as f:
        user_settings = json.load(f)
        symbols = user_settings.get("user_currencies", [])

    if not symbols:
        logger.warning(f"Список пуст или не найден в {file_path}")
        return []

    if not api_key:
        logger.error("API_KEY не найден в переменных окружения")
        return []

    url = "https://api.apilayer.com/exchangerates_data/latest"
    headers = {"apikey": api_key}
    params = {"base": "RUB", "symbols": "USD,EUR"}

    try:
        response = requests.get(url, headers=headers, params=params, timeout=30)
        response.raise_for_status()

        data = response.json()

        rates = data["rates"]

        currency_rates = []

        for currency in symbols:
            if currency in rates and rates[currency] > 0:
                # 1 USD = ? RUB (обратное значение)
                result_rates = 1 / rates[currency]
                currency_rates.append({"currency": currency, "rate": round(result_rates, 2)})
            else:
                logger.warning(f"Курс для {currency} отсутствует или равен 0")

        return currency_rates

    except Exception as e:
        logger.error(f"Неожиданная ошибка: {e}")
        return []


def get_stock_prices() -> List[Dict[str, Any]]:
    """Получает текущие цены акций из S&P 500 через Alpha Vantage API.
    Запрашивает котировки для списка акций, указанных в пользовательских
    настройках. Для соблюдения лимитов API между запросами добавляется
    задержка в 1.1 секунды."""

    load_dotenv()
    api_key = os.getenv("ALPHA_VANTAGE_API_KEY")  # Ключ API из переменной окружения

    file_path = "C:/Users/konev/PycharmProjects/Project_one_coursework/user_settings.json"

    with open(file_path, "r", encoding="utf-8") as f:
        user_settings = json.load(f)
        symbols = user_settings.get("user_stocks", [])

    if not symbols:
        logger.warning(f"Список пуст или не найден в {file_path}")
        return []

    if not api_key:
        logger.error("ALPHA_VANTAGE_API_KEY не найден в переменных окружения")
        return []

    url = "https://www.alphavantage.co/query"
    stock_prices = []

    for i, symbol in enumerate(symbols):
        try:
            params = {"function": "GLOBAL_QUOTE", "symbol": symbol, "apikey": api_key}
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()

            # обработка сообщений о лимитах/ошибках API
            if "Information" in data or "Note" in data or "Error Message" in data:
                logger.warning(f"API вернуло сообщение вместо котировки для {symbol}: {data}")
                # можно сделать break, чтобы не тратить запросы дальше
                continue

            quote = data.get("Global Quote")  # ВАЖНО: правильный ключ
            if quote and "05. price" in quote:
                stock_prices.append(
                    {
                        "symbol": symbol,
                        "price": float(quote["05. price"]),
                    }
                )
            else:
                logger.warning(f"Нет котировки для {symbol}. Ответ: {data}")

            # соблюдаем лимит: не чаще 1 запроса/сек
            if i < len(symbols) - 1:
                time.sleep(1.1)

        except Exception as e:
            logger.error(f"Ошибка при получении данных для {symbol}: {e}")

    return stock_prices
