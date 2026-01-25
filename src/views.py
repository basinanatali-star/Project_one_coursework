import json
from typing import Optional
from src.utils import (
    get_greeting,
    get_cards,
    get_top_transactions,
    get_currency_rates,
    get_stock_prices,
    get_transactions_xlsx,
)


def main_page(input_datetime_str: str) -> Optional[str]:
    """Главная функция, принимающая строку с датой и временем и возвращающая JSON-ответ со всеми требуемыми данными"""

    # Читаем данные из файла
    cards_data = get_transactions_xlsx("C:/Users/konev/PycharmProjects/Project_one_coursework/data/operations.xlsx")

    greeting = get_greeting(input_datetime_str)
    cards = get_cards(cards_data)
    top_transactions = get_top_transactions(cards_data, 5)
    currency_rates = get_currency_rates()
    stock_prices = get_stock_prices()

    response = {
        "greeting": greeting,
        "cards": cards,
        "top_transactions": top_transactions,
        "currency_rates": currency_rates,
        "stock_prices": stock_prices,
    }

    return json.dumps(response, ensure_ascii=False, indent=2)
