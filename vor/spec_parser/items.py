"""Извлечение, фильтрация и конвертация позиций СО."""

from __future__ import annotations

from typing import Any

import pandas as pd
from loguru import logger

from vor.exceptions import SpecParseError
from vor.models import SpecItem
from vor.spec_parser.columns import (
    _clean_text,
    _looks_like_system_section,
)
from vor.spec_parser.constants import _CATEGORIES, _MERGE_RE
from vor.spec_parser.rooms import _ROOM_RE, _extract_room


def _extract_items(
    df: pd.DataFrame,
    col_map: dict[str, int],
    section_map: dict[int, str],
) -> pd.DataFrame:
    """Извлечь данные в унифицированный DataFrame.

    Args:
        df: DataFrame, прочитанный из Excel.
        col_map: Маппинг названия колонки → индекс.
        section_map: Маппинг индекса строки → название секции.

    Returns:
        DataFrame с колонками:
        'row_id', 'section', 'code', 'type_mark', 'name', 'unit',
        'quantity', 'note'.
    """
    # Извлекаем данные по найденным индексам
    data: dict[str, list[Any]] = {
        "row_id": [],
        "section": [],
        "category": [],
        "code": [],
        "type_mark": [],
        "name": [],
        "unit": [],
        "quantity": [],
        "note": [],
        "room": [],
    }

    # Текущая секция для ffill
    current_section = ""
    # Текущее помещение (для санприборов)
    current_room = ""
    # Текущая категория (раздел СО) для ffill
    current_category = ""

    # Пропускаем строку заголовка (индекс 0)
    for row_idx in range(1, len(df)):
        row = df.iloc[row_idx]

        # Обновляем текущую секцию и пропускаем строку-раздел.
        # Категорийные заголовки (например, «Оборудование») не должны
        # перекрывать название системы.
        if row_idx in section_map:
            candidate_section = section_map[row_idx]
            candidate_clean = _clean_text(candidate_section).lower()

            # Категорийные заголовки («Оборудование», «Трубопроводы»…)
            # задают категорию, но не перекрывают название системы.
            matched_category = None
            for key, canonical in _CATEGORIES.items():
                if candidate_clean.startswith(key):
                    matched_category = canonical
                    break
            if matched_category is not None:
                current_category = matched_category
                continue

            if _ROOM_RE.match(candidate_clean):
                current_room = _clean_text(candidate_section)
                continue

            if not current_section or _looks_like_system_section(candidate_section):
                current_section = candidate_section
                current_category = ""
            continue

        # Извлекаем значения
        type_mark = str(row.iloc[col_map["type_mark"]]).strip()
        name = str(row.iloc[col_map.get("name", col_map["type_mark"] + 1)]).strip()
        code = ""
        if "code" in col_map:
            code = str(row.iloc[col_map["code"]]).strip()
        unit = ""
        if "unit" in col_map:
            unit = str(row.iloc[col_map["unit"]]).strip()
        quantity_raw = row.iloc[col_map["quantity"]] if "quantity" in col_map else ""
        note = ""
        if "note" in col_map:
            note = str(row.iloc[col_map["note"]]).strip()

        # Применяем ffill ТОЛЬКО для section
        section = current_section if current_section else ""

        # Fallback: если секция не определена — берём из колонки B (индекс 1)
        if not section:
            section = str(row.iloc[1]).strip()

        # row_id = номер строки в Excel (соответствует row_idx)
        data["row_id"].append(row_idx)
        data["section"].append(section)
        data["category"].append(current_category)
        data["code"].append(code)
        data["type_mark"].append(type_mark)
        data["name"].append(name)
        data["unit"].append(unit)
        data["quantity"].append(quantity_raw)
        data["note"].append(note)
        data["room"].append(_extract_room(note) or current_room)

    items_df = pd.DataFrame(data)

    # Отсеиваем пустые строки и мусор
    items_df = _filter_items(items_df)

    logger.debug("Извлечено {} позиций (после фильтрации)", len(items_df))

    return items_df


def _filter_items(df: pd.DataFrame) -> pd.DataFrame:
    """Отсеять пустые строки и строки-маркеры.

    Args:
        df: DataFrame с извлечёнными данными.

    Returns:
        Отфильтрованный DataFrame.
    """
    # 1. Полностью пустые строки
    mask = df.notna().any(axis=1)
    df = df[mask].copy()

    # 2. Строки с ключевыми словами-маркерами (по целым словам:
    #    "сшитого" не содержит слова "итого")
    merge_mask = pd.Series(False, index=df.index)
    for col in ["section", "name", "note", "type_mark"]:
        if col in df.columns:
            merge_mask |= df[col].astype(str).str.contains(_MERGE_RE, na=False)
    df = df[~merge_mask]

    # 3. Строки без type_mark и без name
    has_type = df["type_mark"].astype(str).str.strip().astype(bool)
    has_name = df["name"].astype(str).str.strip().astype(bool)
    df = df[has_type | has_name]

    # 4. Валидность позиции:
    #    есть количество и (наименование или тип)
    #    ИЛИ есть наименование и единица (позиции без количества).
    if "quantity" in df.columns:
        qty_nums = pd.to_numeric(df["quantity"], errors="coerce").fillna(0)
        has_qty = qty_nums > 0
        has_unit = df["unit"].astype(str).str.strip().astype(bool)
        valid = (has_qty & (has_name | has_type)) | (has_name & has_unit)
        df = df[valid]

    return df.reset_index(drop=True)


def _validate_items(df: pd.DataFrame) -> pd.DataFrame:
    """Базовая валидация перед конвертацией в SpecItem.

    Строки с пустым type_mark НЕ пропускаются (только warning в лог):
    такие позиции могут быть валидны, если заполнены name/unit/quantity.
    Некорректное количество — ошибка.

    Args:
        df: DataFrame с извлечёнными данными.

    Returns:
        DataFrame без изменений (кроме проверки quantity).

    Raises:
        SpecParseError: Если quantity не число.
    """
    # Проверяем type_mark — только предупреждаем, не фильтруем
    empty_type = df["type_mark"].astype(str).str.strip().eq("")
    if empty_type.any():
        bad_rows = df.loc[empty_type, "row_id"].tolist()
        logger.warning("Строки с пустым type_mark (оставлены): {}", bad_rows)

    # Проверяем quantity
    if "quantity" in df.columns:
        qty_series = pd.to_numeric(df["quantity"], errors="coerce")
        invalid_qty = qty_series.isna() & df["quantity"].astype(str).str.strip().ne("")
        if invalid_qty.any():
            bad_row = df.loc[invalid_qty, "row_id"].iloc[0]
            bad_value = df.loc[invalid_qty, "quantity"].iloc[0]
            raise SpecParseError(
                f"Некорректное количество в строке {bad_row}: {bad_value}"
            )

    return df


def _to_spec_items(
    df: pd.DataFrame,
    source_sheet: str = "",
) -> list[SpecItem]:
    """Конвертировать DataFrame в list[SpecItem].

    Позиции с пустым type_mark не пропускаются: в качестве типа/марки
    используется name. Пропускаются только строки, где пуста unit
    или quantity == 0.

    Args:
        df: DataFrame с извлечёнными данными.
        source_sheet: Имя листа источника.

    Returns:
        Список SpecItem.
    """
    items: list[SpecItem] = []
    skipped = 0

    for _, row in df.iterrows():
        # row_id = df_index + 1 (Excel 1-based, pandas 0-based)
        row_id = int(row["row_id"])

        unit = str(row["unit"]).strip()

        # Конвертируем quantity
        quantity_raw = row["quantity"]
        qty_num = pd.to_numeric(quantity_raw, errors="coerce")
        quantity = 0.0 if pd.isna(qty_num) else float(qty_num)

        if not unit or quantity == 0:
            logger.warning(
                "Пропущена строка {}: unit='{}', quantity={}",
                row_id,
                unit,
                quantity,
            )
            skipped += 1
            continue

        # Пустой type_mark — не пропускаем: используем name как тип/марку.
        type_mark = str(row["type_mark"]).strip()
        name = str(row["name"]).strip()
        if not type_mark:
            type_mark = name

        code = str(row["code"]).strip() if "code" in df.columns else ""

        item = SpecItem(
            row_id=row_id,
            section=str(row["section"]).strip(),
            category=(
                str(row["category"]).strip() or None
                if "category" in df.columns
                else None
            ),
            code=code,
            type_mark=type_mark,
            name=name,
            unit=unit,
            quantity=quantity,
            note=str(row["note"]).strip() if str(row["note"]).strip() else None,
            source_sheet=source_sheet,
            room=(str(row["room"]).strip() or None if "room" in df.columns else None),
        )
        items.append(item)

    logger.info("Сконвертировано {} позиций (пропущено: {})", len(items), skipped)

    return items
