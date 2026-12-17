"""Определение строк-разделов (систем) в таблице СО."""

from __future__ import annotations

import pandas as pd
from loguru import logger

from vor.spec_parser.columns import (
    _clean_text,
    _looks_like_system_section,
)
from vor.spec_parser.constants import _SECTION_RE


def _detect_sections(
    df: pd.DataFrame,
    col_map: dict[str, int] | None = None,
) -> dict[int, str]:
    """Определить строки-разделы и вернуть маппинг индекс→название.

    Строка считается разделом, если:
    - Содержит текст, начинающийся с обозначения системы
      (В1, ОВ2, К1 и т.д.).
    - ИЛИ не содержит число в колонке количества
      (пустая или 0) И содержит текст в строке.

    Args:
        df: DataFrame, прочитанный из Excel.
        col_map: Маппинг колонок (если уже определён).

    Returns:
        dict[int, str]: ключ — индекс строки (0-based),
        значение — название секции.
        Пустой dict, если секций нет.
    """
    section_map: dict[int, str] = {}

    quantity_col: int | None = None
    if col_map is not None and "quantity" in col_map:
        quantity_col = col_map["quantity"]

    if quantity_col is None:
        # Колонка A содержит номера граф «1»..«9» и не является
        # количеством — ищем числовой столбец начиная с индекса 1.
        for col in df.columns:
            if col == 0:
                continue
            series = pd.to_numeric(df[col], errors="coerce")
            if series.notna().sum() > 0:
                quantity_col = col
                break

    for row_idx in range(1, len(df)):
        row = df.iloc[row_idx]

        # Собираем текст из всех колонок. Повторяющиеся значения
        # (объединённые ячейки) учитываем один раз.
        parts: list[str] = []
        for col in df.columns:
            val = str(row[col]).strip()
            if val and val not in parts:
                parts.append(val)
        row_text = " ".join(parts).strip()

        cleaned_text = _clean_text(row_text)

        # Проверяем по паттерну раздела (ищем в начале строки)
        if _SECTION_RE.search(cleaned_text) or _looks_like_system_section(cleaned_text):
            section_map[row_idx] = row_text
            logger.debug("Найден раздел на строке {}: {}", row_idx, row_text)
            continue

        # Проверяем по пустому количеству + наличию текста
        if quantity_col is not None:
            qty_val = row[quantity_col]
            try:
                qty_num = float(qty_val) if qty_val else 0.0
            except (ValueError, TypeError):
                qty_num = 0.0

            if qty_num == 0 and row_text:
                section_map[row_idx] = row_text
                logger.debug(
                    "Найден раздел (по количеству) на строке {}: {}",
                    row_idx,
                    row_text,
                )

    logger.debug("Определено {} секций", len(section_map))

    return section_map
