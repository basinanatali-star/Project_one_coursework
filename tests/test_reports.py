import json
import os
import re
import pandas as pd
import tempfile
from typing import Dict

from src.reports import default_filename, save_to_json_file, save_report, spending_by_category

def test_default_filename() -> None:

    result = default_filename("my_report")
    assert result.startswith("my_report_")
    assert result.endswith(".json")
    pattern = r"my_report_\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}\.json"
    assert re.match(pattern, result), f"Имя файла не соответствует формату: {result}"

    names = ["report1", "spending_by_category", "test_func", "123", "имя_функции"]

    for name in names:
        result = default_filename(name)
        assert result.startswith(f"{name}_")
        assert result.endswith(".json")

def test_save_to_json_file()-> None:
    df = pd.DataFrame({
        'Категория': ['Аптеки', 'Цветы'],
        'Сумма операции': [-1075.4, -750.0]
    })
    test_data = [
        {'Категория': 'Аптеки', 'Сумма операции': -1075.4},
        {'Категория': 'Цветы', 'Сумма операции': -750.0}
    ]
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as tmp:
        test_file = tmp.name
        save_to_json_file(test_data, test_file)
        assert os.path.exists(test_file), "Файл должен существовать"
        assert os.path.getsize(test_file) > 0, "Файл не должен быть пустым"

        with open(test_file, 'r', encoding='utf-8') as f:
            loaded_data = json.load(f)
        assert isinstance(loaded_data, list), "Данные должны быть списком"
        assert len(loaded_data) == 2, "Должно быть 2 элемента"

        save_to_json_file(df, test_file)
        assert os.path.exists(test_file), "Файл должен быть создан"

        with open(test_file, 'r', encoding='utf-8') as f:
            loaded_data = json.load(f)
        assert isinstance(loaded_data, list), "DataFrame должен превратиться в список"
        assert len(loaded_data) == 2, "Должно быть 3 записи"

def test_save_report() -> None:
    @save_report
    def test_func() -> pd.DataFrame:
        return pd.DataFrame({'x': [1, 2, 3]})

    result = test_func()
    assert isinstance(result, pd.DataFrame), "Должен вернуться DataFrame"
    assert len(result) == 3, "Некорректные данные"

    temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False)
    temp_filename = temp_file.name
    temp_file.close()

    @save_report(temp_filename)
    def test_func2() -> Dict[str, str]:
        return {"result": "test"}

    result = test_func2()

    assert result == {"result": "test"}, "Должны вернуться исходные данные"
    assert os.path.exists(temp_filename), "Файл должен быть создан"

    with open(temp_filename, 'r') as f:
        data = json.load(f)

    assert data == {"result": "test"}, "Некорректные данные в файле"

def test_spending_by_category() -> None:

    test_data = pd.DataFrame({
        'Дата операции': ['15.01.2024', '20.12.2023', '05.11.2023', '01.10.2023'],
        'Категория': ['Еда', 'Еда', 'Транспорт', 'Еда'],
        'Сумма платежа': ['-100.50', '-200.00', '-50.00', '-300.00']
    })
    result = spending_by_category(test_data, 'Еда', '2024-01-15')
    assert isinstance(result, pd.DataFrame), "Должен вернуться DataFrame"
    assert len(result) == 1, "Должна быть одна строка результата"
    assert result.iloc[0]['category'] == 'Еда', "Некорректная категория"
    assert result.iloc[0]['total_spent'] > 0, "Должна быть сумма трат"

    test_data = pd.DataFrame({
        'Дата операции': ['15.01.2024', '20.12.2023'],
        'Категория': ['Транспорт', 'Транспорт'],
        'Сумма платежа': ['-100.50', '-200.00']
    })
    result = spending_by_category(test_data, 'Еда', '2024-01-15')
    assert result.iloc[0]['total_spent'] == 0.0, "Сумма должна быть 0"
    assert result.iloc[0]['transactions_count'] == 0, "Количество должно быть 0"

    test_data = pd.DataFrame({
        'Date': ['2024-01-15'],
        'Category': ['Еда'],
        'Amount': [-100.50]
    })
    result = spending_by_category(test_data, 'Еда')
    assert 'error' in result.columns, "Должна быть колонка с ошибкой"
    assert result.iloc[0]['total_spent'] == 0.0, "Сумма должна быть 0 при ошибке"