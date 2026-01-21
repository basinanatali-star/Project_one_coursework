import logging
import pandas as pd
from datetime import datetime
from typing import List, Dict, Optional

logger = logging.getLogger()


def analyze_cashback_categories(cards_data: List[Dict], year: int, month: int) -> Optional[Dict[str, int]]:
    """Анализирует кэшбэк по категориям за указанный месяц и год.
    Обрабатывает список транзакций, извлекает информацию о кэшбэке
    по каждой категории за указанный период и суммирует значения."""

    cashback_by_category: Dict[str, int] = {}

    # Проходим по всем транзакциям
    for transaction in cards_data:
        try:
            date_str = transaction.get("Дата операции")
            if not date_str:
                continue
            if isinstance(date_str, str):
                # Если дата в строковом формате
                try:
                    # Попробуем разные форматы дат
                    try:
                        transaction_date = datetime.strptime(date_str, "%d.%m.%Y %H:%M:%S")
                    except ValueError:
                        try:
                            transaction_date = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
                        except ValueError:
                            transaction_date = datetime.strptime(date_str, "%d.%m.%Y")
                except ValueError:
                    # Если не удалось распарсить, пропускаем транзакцию
                    continue
            else:
                # Если дата уже в формате datetime
                transaction_date = pd.to_datetime(date_str)

                # Проверяем, что транзакция за нужный месяц и год
            if transaction_date.year == year and transaction_date.month == month:
                category = transaction.get("Категория")
                cashback_value = (
                    transaction.get("Кэшбэк") or transaction.get("Кэшбек") or transaction.get("Cashback") or 0
                )

                if category and cashback_value:
                    try:
                        cashback = int(cashback_value)
                        if cashback > 0:
                            if category in cashback_by_category:
                                cashback_by_category[category] += cashback
                            else:
                                cashback_by_category[category] = cashback
                    except (ValueError, TypeError):
                        continue

        except (KeyError, ValueError, TypeError) as e:
            # Логируем ошибку, но продолжаем обработку остальных транзакций
            logger.debug(f"Ошибка обработки транзакции: {e}")
            continue

    if not cashback_by_category:
        return None

    return cashback_by_category
