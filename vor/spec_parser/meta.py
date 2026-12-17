"""Извлечение метаданных шапки СО (шифр, ревизия, дата)."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

import openpyxl
from loguru import logger

from vor.exceptions import SpecParseError
from vor.spec_parser.constants import (
    _FORMAT_CHARS,
    _META_LOOKAHEAD,
    _META_SCAN_ROWS,
    DEFAULT_SPEC_REVISION,
)


def parse_spec_meta(file_path: str | Path) -> dict[str, str]:
    """Извлечь метаданные СО из шапки (шифр, ревизия, дата).

    Читает первые три строки первого листа и ищет подписи:
    «Наименование основного комплекта…», «Дата», «№ ревизии» /
    «Ревизия». Значение берётся из ближайшей заполненной ячейки справа.

    Fallback, если подпись не найдена:
    - ``spec_code`` — имя файла без расширения;
    - ``date`` — дата последнего изменения файла (YYYY-MM-DD);
    - ``revision`` — ``DEFAULT_SPEC_REVISION``.

    Args:
        file_path: Путь к xlsx-файлу спецификации.

    Returns:
        Словарь ``{"spec_code": ..., "revision": ..., "date": ...}``,
        дата в формате YYYY-MM-DD.

    Raises:
        FileNotFoundError: Если файл не найден.
        SpecParseError: Если файл не удалось открыть.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Файл СО не найден: {path}")

    try:
        workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as e:
        raise SpecParseError(f"Не удалось открыть СО: {path}: {e}") from e

    found: dict[str, str] = {}
    try:
        if workbook.worksheets:
            sheet = workbook.worksheets[0]
            grid = [
                list(row)
                for row in sheet.iter_rows(
                    min_row=1, max_row=_META_SCAN_ROWS, values_only=True
                )
            ]
            for row_idx, row in enumerate(grid):
                for key, value in _extract_meta_from_row(row, grid, row_idx).items():
                    found.setdefault(key, value)
        modified = workbook.properties.modified
    finally:
        workbook.close()

    date_value = found.get("date")
    if not date_value:
        date_value = (
            modified.date().isoformat() if modified else date.today().isoformat()
        )

    if not found.get("revision"):
        logger.warning(
            "Ревизия взята из fallback ({}) — укажите --revision",
            DEFAULT_SPEC_REVISION,
        )
    if not found.get("date"):
        logger.warning(
            "Дата взята из fallback ({}) — укажите --date",
            date_value,
        )

    return {
        "spec_code": found.get("spec_code") or path.stem,
        "revision": found.get("revision") or DEFAULT_SPEC_REVISION,
        "date": date_value,
    }


def _extract_meta_from_row(
    row: list[Any],
    grid: list[list[Any]],
    row_idx: int,
) -> dict[str, str]:
    """Извлечь метаданные из одной строки шапки.

    Значение ищется справа от подписи, затем — под подписью
    (вариант оформления «подпись над значением»).

    Args:
        row: Значения ячеек строки.
        grid: Прочитанные строки шапки.
        row_idx: Индекс строки в grid.

    Returns:
        Словарь найденных ключей с нормализованными значениями.
    """
    found: dict[str, str] = {}

    for idx, value in enumerate(row):
        text = _clean_cell_text(value).lower()
        if not text:
            continue

        if "наименование основного комплекта" in text:
            key = "spec_code"
        elif text.startswith("дата"):
            key = "date"
        elif "ревизи" in text:
            key = "revision"
        else:
            continue

        if key in found:
            continue

        raw = _next_cell_value(row, idx)
        if raw is None or _is_meta_label(raw):
            raw = _value_below(grid, row_idx, idx)
        if raw is None or _is_meta_label(raw):
            continue

        if key == "date":
            found[key] = _normalize_meta_date(raw)
        else:
            found[key] = _clean_cell_text(raw)

    return found


def _value_below(grid: list[list[Any]], row_idx: int, idx: int) -> Any | None:
    """Взять значение из той же колонки следующей строки.

    Args:
        grid: Прочитанные строки шапки.
        row_idx: Индекс строки с подписью.
        idx: Индекс колонки подписи.

    Returns:
        Значение ячейки или None.
    """
    next_idx = row_idx + 1
    if next_idx >= len(grid):
        return None
    next_row = grid[next_idx]
    if idx >= len(next_row):
        return None
    return next_row[idx]


def _is_meta_label(value: Any) -> bool:
    """Проверить, является ли значение подписью шапки.

    Args:
        value: Значение ячейки.

    Returns:
        True, если это текст другой подписи шапки.
    """
    text = _clean_cell_text(value).lower()
    if not text:
        return False
    return (
        "наименование основного комплекта" in text
        or text.startswith("дата")
        or ("ревизи" in text and len(text) < 30)
    )


def _next_cell_value(row: tuple[Any, ...], idx: int) -> Any | None:
    """Найти первое непустое значение справа от подписи.

    Args:
        row: Кортеж значений ячеек строки.
        idx: Индекс ячейки с подписью.

    Returns:
        Значение ячейки или None.
    """
    stop = min(len(row), idx + 1 + _META_LOOKAHEAD)
    for value in row[idx + 1 : stop]:
        if value is not None and _clean_cell_text(value):
            return value
    return None


def _clean_cell_text(value: Any) -> str:
    """Привести значение ячейки к строке без форматных символов.

    Args:
        value: Значение ячейки.

    Returns:
        Очищенная строка (пустая, если значения нет).
    """
    if value is None:
        return ""
    text = str(value)
    for char in _FORMAT_CHARS:
        text = text.replace(char, "")
    return text.strip()


def _normalize_meta_date(value: Any) -> str:
    """Привести значение даты к формату YYYY-MM-DD.

    Args:
        value: Значение ячейки (datetime, date или строка).

    Returns:
        Дата в формате YYYY-MM-DD либо исходный текст.
    """
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()

    text = _clean_cell_text(value)
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y"):
        try:
            return datetime.strptime(text[:10], fmt).date().isoformat()
        except ValueError:
            continue
    return text
