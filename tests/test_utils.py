import pandas as pd

from unittest.mock import patch, mock_open, MagicMock, Mock
from src.utils import (get_greeting, get_transactions_xlsx,
                       get_cards, get_top_transactions, get_currency_rates, get_stock_prices)

def test_get_greeting() -> None:
    result = get_greeting("2024-01-01 08:30:00")
    assert result == "Доброе утро", f"Ожидалось 'Доброе утро', получено '{result}'"

    result = get_greeting("2024-01-01 12:00:00")
    assert result == "Добрый день", f"Ожидалось 'Добрый день', получено '{result}'"

    result = get_greeting("2024-01-01 19:30:00")
    assert result == "Добрый вечер", f"Ожидалось 'Добрый вечер', получено '{result}'"

    result = get_greeting("2024-01-01 02:00:00")
    assert result == "Доброй ночи", f"Ожидалось 'Доброй ночи', получено '{result}'"

    result = get_greeting("неправильная дата")
    assert result == "Добрый день", f"Ожидалось 'Добрый день', получено '{result}'"

@patch('os.path.exists')
@patch('pandas.read_excel')
def test_transactions_xlsx(mock_read_excel: Mock, mock_exists: Mock) -> None:

    mock_exists.return_value = False
    result = get_transactions_xlsx("несуществующий_файл.xlsx")
    assert result == [], f"Ожидался пустой список при отсутствии файла, получено {result}"

    mock_exists.return_value = True
    mock_df = pd.DataFrame([
        {"Номер карты": "1111", "Сумма операции": -100.0},
        {"Номер карты": "2222", "Сумма операции": -200.0}
    ])
    mock_read_excel.return_value = mock_df
    result = get_transactions_xlsx("тестовый_файл.xlsx")
    assert len(result) == 2, f"Ожидалось 2 записи, получено {len(result)}"
    assert result[0]["Номер карты"] == "1111", f"Ожидался номер карты '1111', получено {result[0]['Номер карты']}"
    assert result[1]["Номер карты"] == "2222", f"Ожидался номер карты '2222', получено {result[1]['Номер карты']}"

@patch('os.getenv')
@patch('builtins.open', new_callable=mock_open)
@patch('requests.get')
def test_get_currency_rates(mock_get: Mock, mock_file: Mock, mock_getenv: Mock) -> None:

    mock_getenv.return_value = "test_api_key"
    mock_file.return_value.read.return_value = '{"user_currencies": ["USD", "EUR"]}'
    mock_response = mock_get.return_value
    mock_response.raise_for_status.return_value = None
    mock_response.json.return_value = {
        "rates": {
            "USD": 0.011,  # 1 RUB = 0.011 USD
            "EUR": 0.01  # 1 RUB = 0.01 EUR
        }
    }

    result = get_currency_rates()
    assert len(result) == 2, f"Ожидалось 2 валюты, получено {len(result)}"

    usd_rate = next((item for item in result if item["currency"] == "USD"), None)
    assert usd_rate is not None, "Должен быть курс USD"
    # 1 / 0.011 ≈ 90.91
    assert abs(usd_rate["rate"] - 90.91) < 0.1, f"Ожидался курс USD около 90.91, получено {usd_rate['rate']}"

    mock_getenv.return_value = None
    result = get_currency_rates()
    assert result == [], f"Ожидался пустой список при отсутствии API ключа, получено {result}"

    mock_getenv.return_value = "test_api_key"
    mock_file.return_value.read.return_value = '{"user_currencies": []}'
    result = get_currency_rates()
    assert result == [], f"Ожидался пустой список при пустом списке валют, получено {result}"


def test_get_cards() -> None:

    test_data = [
        {"Номер карты": "1234567890123456", "Сумма операции": -500.0},
        {"Номер карты": "1234567890123456", "Сумма операции": -1500.0},
        {"Номер карты": "9876543210987654", "Сумма операции": -200.0}
    ]
    result = get_cards(test_data)
    assert len(result) == 2, f"Ожидалось 2 карты, получено {len(result)}"
    assert result[0]["last_digits"] == "3456", "Первой должна быть карта с большими расходами"
    assert result[0]["total_spent"] == 2000.0, f"Ожидалась сумма 2000.0, получено {result[0]['total_spent']}"
    assert result[0]["cashback"] == 20.0, f"Ожидался кешбэк 20.0, получено {result[0]['cashback']}"

    test_data = [
        {"Сумма операции": -100.0},  # Нет номера карты
        {"Номер карты": None, "Сумма операции": -200.0},  # Номер карты = None
    ]
    result = get_cards(test_data)
    assert result == [], f"Ожидался пустой список, получено {result}"

    test_data = [
        {"Номер карты": "1234567890123456", "Сумма операции": 1000.0},  # Доход
        {"Номер карты": "1234567890123456", "Сумма операции": -500.0},  # Расход
    ]
    result = get_cards(test_data)
    assert len(result) == 1, f"Ожидалась 1 карта (только с расходами), получено {len(result)}"
    assert result[0]["total_spent"] == 500.0, f"Ожидалась сумма 500.0, получено {result[0]['total_spent']}"

def test_get_top_transactions() -> None:

    result = get_top_transactions([])
    assert result == [], f"Ожидался пустой список, получено {result}"

    test_data = [
        {
            "Номер карты": "1234567890123456",
            "Сумма операции": -10000.0,
            "Статус": "FAILED",
            "Дата операции": "2024-01-01 10:00:00",
            "Категория": "Супермаркеты",
            "Описание": "Покупка"
        }
    ]
    result = get_top_transactions(test_data)
    assert result == [], f"Ожидался пустой список (FAILED транзакции игнорируются), получено {result}"

    test_data = [
        {
            "Номер карты": "1234567890123456",
            "Сумма операции": 5000.0,  # Положительная сумма
            "Статус": "OK",
            "Дата операции": "2024-01-01 10:00:00",
            "Категория": "Возврат",
            "Описание": "Возврат средств"
        }
    ]
    result = get_top_transactions(test_data)
    assert result == [], f"Ожидался пустой список (положительные суммы игнорируются), получено {result}"

    test_data = [
        {
            "Номер карты": "1111",
            "Сумма операции": -100.0,
            "Статус": "OK",
            "Дата операции": "2024-01-01 10:00:00",
            "Категория": "Мелкие покупки",
            "Описание": "Кофе"
        },
        {
            "Номер карты": "2222",
            "Сумма операции": -5000.0,
            "Статус": "OK",
            "Дата операции": "2024-01-01 11:00:00",
            "Категория": "Электроника",
            "Описание": "Ноутбук"
        },
        {
            "Номер карты": "3333",
            "Сумма операции": -1000.0,
            "Статус": "OK",
            "Дата операции": "2024-01-01 12:00:00",
            "Категория": "Одежда",
            "Описание": "Куртка"
        }
    ]
    result = get_top_transactions(test_data, top_n=2)
    assert len(result) == 2, f"Ожидалось 2 транзакции, получено {len(result)}"
    assert result[0]["amount"] == -5000.0, "Первой должна быть самая крупная транзакция"
    assert result[1]["amount"] == -1000.0, "Второй должна быть вторая по величине транзакция"

@patch('os.getenv')
@patch('builtins.open', new_callable=mock_open)
@patch('requests.get')
@patch('time.sleep')
def test_get_stock(mock_sleep: Mock, mock_get: Mock, mock_file: Mock, mock_getenv: Mock) -> None:

    mock_getenv.return_value = "test_api_key"
    mock_file.return_value.read.return_value = '{"user_stocks": ["AAPL", "GOOGL", "MSFT"]}'
    mock_responses = [
        {  # AAPL
            "Global Quote": {
                "05. price": "175.25"
            }
        },
        {  # GOOGL
            "Global Quote": {
                "05. price": "145.50"
            }
        },
        {  # MSFT
            "Global Quote": {
                "05. price": "330.75"
            }
        }
    ]

    mock_get.side_effect = [
        MagicMock(**{
            'raise_for_status.return_value': None,
            'json.return_value': mock_responses[0]
        }),
        MagicMock(**{
            'raise_for_status.return_value': None,
            'json.return_value': mock_responses[1]
        }),
        MagicMock(**{
            'raise_for_status.return_value': None,
            'json.return_value': mock_responses[2]
        })
    ]

    result = get_stock_prices()
    assert len(result) == 3, f"Ожидалось 3 акции, получено {len(result)}"

    aapl = next((item for item in result if item["symbol"] == "AAPL"), None)
    assert aapl is not None, "Должна быть акция AAPL"
    assert aapl["price"] == 175.25, f"Ожидалась цена 175.25 для AAPL, получено {aapl['price']}"

    googl = next((item for item in result if item["symbol"] == "GOOGL"), None)
    assert googl is not None, "Должна быть акция GOOGL"
    assert googl["price"] == 145.50, f"Ожидалась цена 145.50 для GOOGL, получено {googl['price']}"

    msft = next((item for item in result if item["symbol"] == "MSFT"), None)
    assert msft is not None, "Должна быть акция MSFT"
    assert msft["price"] == 330.75, f"Ожидалась цена 330.75 для MSFT, получено {msft['price']}"
    assert mock_sleep.call_count == 2, f"Ожидалось 2 вызова sleep, получено {mock_sleep.call_count}"
