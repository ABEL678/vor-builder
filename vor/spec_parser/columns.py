"""Определение колонок таблицы СО."""

from __future__ import annotations

from typing import Any

import pandas as pd
from loguru import logger

from vor.exceptions import SpecParseError
from vor.references.loader import find_unit, load_spec_layouts
from vor.spec_parser.constants import (
    _FORMAT_CHARS,
    _KEYWORDS,
    _SYSTEM_RE,
)


def _detect_columns(df: pd.DataFrame) -> dict[str, int]:
    """Найти индексы колонок по ключевым словам в первых 20 строках.

    Алгоритм:
    1. YAML override — если `spec_layouts.yaml` задаёт полный набор
       колонок (type_mark, name, unit, quantity), используем его.
    2. Приоритет: физические колонки C (индекс 2) и D (индекс 3).
       Если заголовки совпадают — используем их.
    3. Fallback: ищем все колонки по ключевым словам.
    4. Fallback: позиционная схема ГОСТ 21.110.

    Args:
        df: DataFrame, прочитанный из Excel.

    Returns:
        dict с ключами: 'type_mark', 'name', 'unit', 'quantity', 'note'
        и значениями — индексы колонок (0-based).
        Для позиционной схемы ГОСТ 21.110 добавляется 'code'.

    Raises:
        SpecParseError: Если заголовки не распознаны.
    """
    # --- ШАГ 0: YAML override (spec_layouts.yaml) ---
    yaml_layout = load_spec_layouts()
    if yaml_layout is not None:
        required = {"type_mark", "name", "unit", "quantity"}
        if required.issubset(yaml_layout):
            col_map_yaml = dict(yaml_layout)
            logger.info("Используем YAML-раскладку колонок: {}", col_map_yaml)
            return col_map_yaml

    header_rows = df.head(20)

    # --- ШАГ 1: приоритет физических C/D ---
    type_mark_col: int | None = None
    name_col: int | None = None
    unit_col: int | None = None
    quantity_col: int | None = None
    note_col: int | None = None

    # Проверяем колонку C (индекс 2)
    if df.shape[1] > 2:
        cell_c = str(df.iloc[:, 2].dropna()).lower()
        logger.debug("[DEBUG] cell_c (col 2): {}", repr(cell_c[:100]))
        if any(kw in cell_c for kw in _KEYWORDS["type_mark"]):
            type_mark_col = 2
            logger.debug("[DEBUG] type_mark found at col 2")

    # Колонка D (индекс 3) НЕ проверяем — она не извлекается.
    # Если физическая C совпала — используем её без дополнительных проверок.

    if type_mark_col is not None:
        # Физическая C совпала — ищем остальные по ключевым словам
        for col_idx in range(df.shape[1]):
            if col_idx == type_mark_col:
                continue
            cell = str(df.iloc[:, col_idx].dropna()).lower()
            if name_col is None:
                name_col = _find_col_by_keywords(
                    header_rows, col_idx, _KEYWORDS["name"]
                )
            if unit_col is None:
                unit_col = _find_col_by_keywords(
                    header_rows, col_idx, _KEYWORDS["unit"]
                )
            if quantity_col is None:
                quantity_col = _find_col_by_keywords(
                    header_rows, col_idx, _KEYWORDS["quantity"]
                )
            if note_col is None:
                note_col = _find_col_by_keywords(
                    header_rows, col_idx, _KEYWORDS["note"]
                )
    else:
        # --- ШАГ 2: fallback — ищем все по ключевым словам ---
        for col_idx in range(df.shape[1]):
            cell = str(df.iloc[:, col_idx].dropna()).lower()
            if name_col is None:
                name_col = _find_col_by_keywords(
                    header_rows, col_idx, _KEYWORDS["name"]
                )
            if unit_col is None:
                unit_col = _find_col_by_keywords(
                    header_rows, col_idx, _KEYWORDS["unit"]
                )
            if quantity_col is None:
                quantity_col = _find_col_by_keywords(
                    header_rows, col_idx, _KEYWORDS["quantity"]
                )
            if note_col is None:
                note_col = _find_col_by_keywords(
                    header_rows, col_idx, _KEYWORDS["note"]
                )
            # type_mark — ищем по ключевым словам типа/марки
            if any(kw in cell for kw in _KEYWORDS["type_mark"]):
                type_mark_col = col_idx

    # Собираем результат
    col_map: dict[str, int] = {}
    if type_mark_col is not None:
        col_map["type_mark"] = type_mark_col
    if name_col is not None:
        col_map["name"] = name_col
    if unit_col is not None:
        col_map["unit"] = unit_col
    if quantity_col is not None:
        col_map["quantity"] = quantity_col
    if note_col is not None:
        col_map["note"] = note_col

    # Позиционная схема ГОСТ 21.110 — fallback, если по заголовкам
    # не удалось собрать обязательный набор колонок.
    if not all(k in col_map for k in ("name", "unit", "quantity")):
        positional = _detect_columns_positional(df)
        if positional is not None:
            col_map = positional
            logger.info("Позиционная схема ГОСТ 21.110: {}", col_map)

    # type_mark обязателен
    if "type_mark" not in col_map:
        raise SpecParseError("Не распознана структура таблицы СО")

    logger.debug("Определены колонки: {}", col_map)

    return col_map


def _is_numeric_value(value: Any) -> bool:
    """Проверить, приводится ли значение к числу.

    Args:
        value: Проверяемое значение.

    Returns:
        True, если значение — число (в т.ч. строка с числом).
    """
    if value is None:
        return False
    text = str(value).strip().replace(",", ".")
    if not text:
        return False
    try:
        float(text)
    except (TypeError, ValueError):
        return False
    return True


def _detect_columns_positional(df: pd.DataFrame) -> dict[str, int] | None:
    """Определить колонки по позиционной схеме ГОСТ 21.110.

    Схема: A — №/раздел, B — наименование, C — тип/марка,
    D — код, E — изготовитель, F — единица, G — количество.

    Проверяются только строки-позиции: строка A пуста или содержит
    число (строки-разделы имеют текст в A и исключаются).

    Args:
        df: DataFrame, прочитанный из Excel.

    Returns:
        Маппинг колонок или None, если схема не подтверждена.
    """
    if df.shape[1] < 7:
        return None

    candidate_rows: list[int] = []
    for row_idx in range(1, len(df)):
        col_a = str(df.iloc[row_idx, 0]).strip()
        if col_a and not _is_numeric_value(col_a):
            continue
        values = [
            str(df.iloc[row_idx, col]).strip() for col in range(1, min(df.shape[1], 9))
        ]
        if not any(values):
            continue
        candidate_rows.append(row_idx)

    if not candidate_rows:
        return None

    min_main = min(5, len(candidate_rows))
    min_type = min(3, len(candidate_rows))

    names = [str(df.iloc[i, 1]).strip() for i in candidate_rows]
    names = [v for v in names if len(v) > 3]
    if len(names) < min_main:
        return None

    types = [str(df.iloc[i, 2]).strip() for i in candidate_rows]
    types = [v for v in types if v]
    if len(types) < min_type:
        return None

    units = [str(df.iloc[i, 5]).strip() for i in candidate_rows]
    units = [v for v in units if v]
    if len(units) < min_main:
        return None
    if not all(find_unit(v) is not None for v in units):
        return None

    quantities = [str(df.iloc[i, 6]).strip() for i in candidate_rows]
    quantities = [v for v in quantities if v]
    if len(quantities) < min_main:
        return None
    for value in quantities:
        number = pd.to_numeric(value, errors="coerce")
        if pd.isna(number) or float(number) < 0:
            return None

    return {
        "name": 1,
        "type_mark": 2,
        "code": 3,
        "unit": 5,
        "quantity": 6,
    }


def _clean_text(text: str) -> str:
    """Убрать форматные символы Excel и обрезать пробелы.

    Args:
        text: Исходный текст.

    Returns:
        Очищенный текст.
    """
    return text.translate({ord(ch): None for ch in _FORMAT_CHARS}).strip()


def _looks_like_system_section(text: str) -> bool:
    """Проверить, похож ли текст на название системы (В1, К1, ОВ2).

    Args:
        text: Название раздела.

    Returns:
        True, если текст начинается с обозначения системы.
    """
    return bool(_SYSTEM_RE.match(_clean_text(text)))


def _find_col_by_keywords(
    header_rows: pd.DataFrame,
    col_idx: int,
    keywords: list[str],
) -> int | None:
    """Проверить, содержит ли колонка хотя бы одно ключевое слово.

    Args:
        header_rows: Первые 20 строк DataFrame.
        col_idx: Индекс колонки.
        keywords: Список ключевых слов.

    Returns:
        col_idx, если найдено совпадение, иначе None.
    """
    for row_idx in range(header_rows.shape[0]):
        cell = str(header_rows.iloc[row_idx, col_idx]).lower()
        if any(kw in cell for kw in keywords):
            return col_idx
    return None
