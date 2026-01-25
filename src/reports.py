import json
import logging
from functools import wraps
from datetime import datetime
from typing import Optional, Callable, Any, Union
import pandas as pd

# Логгер для сообщений
logger = logging.getLogger(__name__)


def default_filename(report_func_name: str) -> str:
    """Генерирует имя файла отчета "по умолчанию"."""

    now = datetime.now()
    ts = now.strftime("%Y-%m-%d_%H-%M-%S")
    return f"{report_func_name}_{ts}.json"


def save_to_json_file(result: Any, filename: str) -> None:  # result - any(любой), filename - str (строковый тип)
    """Автоматически преобразует pandas DataFrame в список словарей
    для корректного сохранения в JSON формате."""

    try:

        if isinstance(result, pd.DataFrame):
            data_for_json = result.to_dict(orient="records")
        else:
            data_for_json = result

        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data_for_json, f, ensure_ascii=False, indent=2)

        logger.info("Отчет сохранен в файл: %s", filename)

    except Exception as e:
        # Если что-то пошло не так — логируем ошибку
        logger.exception("Не удалось сохранить отчет в %s. Ошибка: %s", filename, e)


def save_report(arg: Union[None, str, Callable] = None) -> Any:
    """Декоратор для функций-отчетов, сохраняющий результат в JSON файл.

    Поддерживает два режима использования:
    1. Без параметров: сохраняет в файл с автоматически сгенерированным именем
    2. С параметром-строкой: сохраняет в файл с указанным именем
    """
    # первый вариант - @save_report без скобок
    if callable(arg):
        func = arg

        @wraps(func)  # <-- сохраняем метаданные оригинальной функции
        def wrapper_without_parameters(*args: Any, **kwargs: Any) -> Any:
            """Обертка для функции отчета (режим без параметров).
            Вызывает оригинальную функцию, сохраняет результат в файл
            с автоматически сгенерированным именем и возвращает результат.
            """
            result = func(*args, **kwargs)
            # делаем имя файла по умолчанию
            filename = default_filename(func.__name__)
            # сохраняем результат
            save_to_json_file(result, filename)
            # возвращаем результат (важно, чтобы функция в программе работала дальше)
            return result

        return wrapper_without_parameters

    # второй вариант - @save_report("имя.json") или @save_report()
    def decorator(func: Callable) -> Callable:

        @wraps(func)
        def wrapper_with_parameters(*args: Any, **kwargs: Any) -> Any:
            """Обертка для функции отчета (режим с параметрами).
            Вызывает оригинальную функцию, сохраняет результат в указанный
            файл или в файл с автоматически сгенерированным именем.
            """
            result = func(*args, **kwargs)
            filename = arg if isinstance(arg, str) else default_filename(func.__name__)
            save_to_json_file(result, filename)
            return result

        return wrapper_with_parameters

    return decorator


@save_report
def spending_by_category(transactions: pd.DataFrame, category: str, date: Optional[str] = None) -> pd.DataFrame:
    """Рассчитывает траты по заданной категории за последние три месяца.

    Функция фильтрует транзакции по указанной категории и периоду
    (три месяца от указанной даты или текущей даты), суммирует расходы
    и возвращает сводный отчет."""

    # Сначала, если датафрейм пустой — сразу отдаем нули
    if transactions is None or transactions.empty:
        logger.warning("транзакции пусты или None")
        return pd.DataFrame(
            [{"category": category, "date_from": None, "date_to": None, "total_spent": 0.0, "transactions_count": 0}]
        )

    # 1) определяем "дату отсчета"
    if date is None:
        ref_date = pd.Timestamp.today().normalize()  # сегодня (без времени)
    else:
        parsed_date = pd.to_datetime(date, errors="coerce")
        if pd.isna(parsed_date):
            logger.warning("Неверный формат даты: %s. Используется сегодняшняя дата.", date)
            ref_date = pd.Timestamp.today().normalize()
        else:
            ref_date = parsed_date.normalize()

    # 2) границы периода: последние 3 месяца от ref_date
    date_from = (ref_date - pd.DateOffset(months=3)).replace(day=1)

    # 3) проверим что нужные колонки существуют
    needed_cols = {"Дата операции", "Категория", "Сумма платежа"}
    if not needed_cols.issubset(set(transactions.columns)):
        logger.error("transactions dataframe должен содержать столбцы: %s", needed_cols)
        return pd.DataFrame(
            [
                {
                    "category": category,
                    "date_from": str(date_from.date()),
                    "date_to": str(ref_date.date()),
                    "total_spent": 0.0,
                    "transactions_count": 0,
                    "error": f"Missing columns: {needed_cols - set(transactions.columns)}",
                }
            ]
        )

    # 4) копия данных (чтобы не менять входной датафрейм)
    df = transactions.copy()

    # 5) приводим даты к нормальному виду
    df["Дата операции"] = pd.to_datetime(df["Дата операции"], dayfirst=True, errors="coerce")
    df = df.dropna(subset=["Дата операции"])

    # 6) фильтруем: категория + нужный период
    filtered = df[
        (df["Категория"] == category) & (df["Дата операции"] >= date_from) & (df["Дата операции"] <= ref_date)
    ].copy()

    if filtered.empty:
        logger.info(f"Нет транзакций по категории {category} за период с {date_from.date()} по {ref_date.date()}")
        return pd.DataFrame(
            [
                {
                    "category": category,
                    "date_from": str(date_from.date()),
                    "date_to": str(ref_date.date()),
                    "total_spent": 0.0,
                    "transactions_count": 0,
                }
            ]
        )

    # 7) приводим amount к числу (если вдруг строки)
    filtered["Сумма платежа"] = pd.to_numeric(filtered["Сумма платежа"], errors="coerce")
    filtered["Сумма платежа"] = filtered["Сумма платежа"].fillna(0)

    total_spent = filtered["Сумма платежа"].abs().sum()

    # 8) в итоге возвращаем итоговый отчет одной строкой
    result = pd.DataFrame(
        [
            {
                "category": category,
                "date_from": str(date_from.date()),
                "date_to": str(ref_date.date()),
                "total_spent": round(total_spent, 2),
                "transactions_count": int(len(filtered)),
            }
        ]
    )

    return result
