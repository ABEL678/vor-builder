"""Утилиты для работы с датами.

Используются для парсинга даты ревизии СО и форматирования дат
в ВОР.

Поддерживаемые форматы:
    - "15.10.2026" (ДД.ММ.ГГГГ) — основной
    - "15/10/2026" (ДД/ММ/ГГГГ)
    - "2026-10-15" (ISO, ГГГГ-ММ-ДД)
    - Excel serial (число, например 46364)

Пример:

    from vor.utils.dates import parse_date, format_date

    d = parse_date("15.10.2026")
    format_date(d)  # "15.10.2026"
"""

import re
from datetime import date, datetime, timedelta

from vor.exceptions import SpecParseError

# Основной формат для вывода
DATE_FORMAT = "%d.%m.%Y"

# Дата начала Excel-эпохи (1900-01-01, но Excel считает 1900
# високосным годом, поэтому есть поправка)
EXCEL_EPOCH = date(1899, 12, 30)

# Регулярные выражения для распознавания форматов
_RE_DD_MM_YYYY = re.compile(r"^(\d{1,2})[./](\d{1,2})[./](\d{4})$")
_RE_YYYY_MM_DD = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")


def parse_date(value: str | int | float | date | datetime | None) -> date:
    """Распарсить дату из разных форматов.

    Поддерживает:
        - date / datetime — возвращает как есть (для date) или
          приводит к date (для datetime);
        - строку в формате ДД.ММ.ГГГГ или ДД/ММ/ГГГГ;
        - строку в формате ISO ГГГГ-ММ-ДД;
        - число (Excel serial date).

    Args:
        value: Значение для парсинга.

    Returns:
        Объект date.

    Raises:
        SpecParseError: Если формат не распознан.

    Examples:
        >>> parse_date("15.10.2026")
        datetime.date(2026, 10, 15)
        >>> parse_date("2026-10-15")
        datetime.date(2026, 10, 15)
        >>> parse_date(date(2026, 10, 15))
        datetime.date(2026, 10, 15)
    """
    if value is None:
        raise SpecParseError("Дата не может быть None")

    # datetime → date
    if isinstance(value, datetime):
        return value.date()

    # date → date
    if isinstance(value, date):
        return value

    # Число → Excel serial
    if isinstance(value, (int, float)):
        return excel_serial_to_date(value)

    # Строка
    if isinstance(value, str):
        s = value.strip()
        if not s:
            raise SpecParseError("Пустая строка не может быть датой")

        # ДД.ММ.ГГГГ или ДД/ММ/ГГГГ
        m = _RE_DD_MM_YYYY.match(s)
        if m:
            day, month, year = (int(g) for g in m.groups())
            try:
                return date(year, month, day)
            except ValueError as e:
                raise SpecParseError(f"Некорректная дата: {value}") from e

        # ISO ГГГГ-ММ-ДД
        m = _RE_YYYY_MM_DD.match(s)
        if m:
            year, month, day = (int(g) for g in m.groups())
            try:
                return date(year, month, day)
            except ValueError as e:
                raise SpecParseError(f"Некорректная дата: {value}") from e

        raise SpecParseError(f"Не распознан формат даты: {value!r}")

    raise SpecParseError(f"Неподдерживаемый тип даты: {type(value).__name__}")


def format_date(d: date | datetime | None) -> str:
    """Отформатировать дату в ДД.ММ.ГГГГ.

    Args:
        d: Объект date, datetime или None.

    Returns:
        Строка в формате ДД.ММ.ГГГГ или пустая строка, если None.

    Examples:
        >>> format_date(date(2026, 10, 15))
        '15.10.2026'
        >>> format_date(None)
        ''
    """
    if d is None:
        return ""
    if isinstance(d, datetime):
        d = d.date()
    return d.strftime(DATE_FORMAT)


def excel_serial_to_date(serial: int | float) -> date:
    """Конвертировать Excel serial date в объект date.

    Excel хранит даты как количество дней от 1900-01-01.
    Особенность: Excel считает 1900 високосным годом (ошибка),
    поэтому для серий > 60 нужна поправка.

    Args:
        serial: Число (Excel serial date).

    Returns:
        Объект date.

    Raises:
        SpecParseError: Если serial вне допустимого диапазона.

    Examples:
        >>> excel_serial_to_date(46364)
        datetime.date(2026, 12, 15)
    """
    if not isinstance(serial, (int, float)):
        raise SpecParseError(
            f"Excel serial должен быть числом, не {type(serial).__name__}"
        )

    serial_int = int(serial)
    if serial_int < 1:
        raise SpecParseError(f"Excel serial вне диапазона: {serial}")

    # Поправка на ошибку Excel с 1900 годом
    if serial_int > 60:
        serial_int -= 1

    try:
        return EXCEL_EPOCH + timedelta(days=serial_int)
    except OverflowError as e:
        raise SpecParseError(f"Excel serial вне диапазона: {serial}") from e


def date_to_excel_serial(d: date) -> int:
    """Конвертировать дату в Excel serial.

    Args:
        d: Объект date.

    Returns:
        Число (Excel serial date).

    Examples:
        >>> date_to_excel_serial(date(2026, 10, 15))
        46359
    """
    delta = d - EXCEL_EPOCH
    serial = delta.days
    # Обратная поправка на ошибку Excel с 1900 годом
    if serial >= 60:
        serial += 1
    return serial


def is_valid_date(value: str | int | float | None) -> bool:
    """Проверить, можно ли распарсить значение как дату.

    Args:
        value: Значение для проверки.

    Returns:
        True, если parse_date не вызовет исключение.

    Examples:
        >>> is_valid_date("15.10.2026")
        True
        >>> is_valid_date("abc")
        False
    """
    try:
        parse_date(value)
        return True
    except SpecParseError:
        return False


# ============================================
# КОНЕЦ ФАЙЛА
# ============================================
