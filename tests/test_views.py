import json
import pytest

from src.views import main_page

def test_main_page() -> None:

    try:
      result = main_page("2024-01-15 14:30:00")

      assert result is not None, "Функция вернула None"
      assert isinstance(result, str), f"Функция должна возвращать строку, а вернула {type(result)}"

      data = json.loads(result)

      assert isinstance(data, dict), f"JSON должен быть словарем, а получен {type(data)}"
    except json.JSONDecodeError as e:
        pytest.fail(f"Некорректный JSON: {e}\nРезультат функции: {result}")
    except AssertionError as e:
        pytest.fail(f"Ошибка проверки: {e}")
    except Exception as e:
        pytest.fail(f"Неожиданная ошибка: {e}")

    expected_keys = ["greeting", "cards", "top_transactions", "currency_rates", "stock_prices"]
    for key in expected_keys:
        assert key in data, f"Отсутствует ключ: {key}"

        assert isinstance(data["greeting"], str), "greeting должен быть строкой"
        assert isinstance(data["cards"], list), "cards должен быть списком"
        assert isinstance(data["top_transactions"], list), "top_transactions должен быть списком"
        assert isinstance(data["currency_rates"], (dict, list)), "currency_rates должен быть dict или list"
        assert isinstance(data["stock_prices"], (dict, list)), "stock_prices должен быть dict или list"
