"""Публичные функции парсинга СО."""

from __future__ import annotations

from pathlib import Path

from loguru import logger

from vor.exceptions import SpecParseError
from vor.models import SpecItem
from vor.spec_parser.columns import _detect_columns
from vor.spec_parser.excel import _read_excel
from vor.spec_parser.items import (
    _extract_items,
    _to_spec_items,
    _validate_items,
)
from vor.spec_parser.sections import _detect_sections


def parse_spec(file_path: str | Path) -> list[SpecItem]:
    """Распарсить спецификацию оборудования из xlsx-файла.

    Читает первый лист файла, определяет структуру таблицы,
    извлекает позиции в list[SpecItem].

    Args:
        file_path: Путь к xlsx-файлу спецификации.

    Returns:
        Список SpecItem — позиций СО.

    Raises:
        FileNotFoundError: Если файл не найден.
        SpecParseError: Если структура файла не распознана
            или данные некорректны.
    """
    return parse_spec_sheet(file_path, sheet_name=0)


def parse_spec_sheet(
    file_path: str | Path,
    sheet_name: str | int = 0,
) -> list[SpecItem]:
    """Распарсить конкретный лист xlsx-файла.

    Args:
        file_path: Путь к xlsx-файлу.
        sheet_name: Имя или индекс листа.

    Returns:
        Список SpecItem — позиций СО.

    Raises:
        FileNotFoundError: Если файл не найден.
        SpecParseError: Если лист не найден или структура не распознана.
    """
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"Файл не найден: {file_path}")

    if file_path.suffix.lower() not in (".xlsx", ".xlsm"):
        raise SpecParseError("Формат файла не поддерживается. Ожидается .xlsx")

    logger.info("Парсинг СО: {} (лист: {})", file_path, sheet_name)

    # 1. Читаем Excel
    df = _read_excel(file_path, sheet_name)

    if df.empty:
        raise SpecParseError(f"Лист '{sheet_name}' пуст: {file_path}")

    # 2. Определяем колонки
    col_map = _detect_columns(df)

    # 3. Определяем секции
    section_map = _detect_sections(df, col_map)

    # 4. Извлекаем данные
    df_items = _extract_items(df, col_map, section_map)

    # 5. Валидируем
    df_items = _validate_items(df_items)

    # 6. Конвертируем в SpecItem
    items = _to_spec_items(df_items, file_path.name)

    logger.info("Парсинг завершён: {} позиций", len(items))

    return items
