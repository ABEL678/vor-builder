"""Парсер спецификаций оборудования (СО).

Читает Excel-файлы (.xlsx) спецификаций оборудования, определяет
структуру таблицы, извлекает позиции в унифицированный формат
list[SpecItem].

Правила извлечения:
- Колонка C (тип/марка) — извлекается ОБЯЗАТЕЛЬНО.
- Колонка D (код обозначения) — НЕ извлекается.
- row_id (номер строки в Excel) — сохраняется для прослеживаемости.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd
from loguru import logger

from vor.exceptions import SpecParseError
from vor.models import SpecItem

# Паттерны для определения секций (разделов)
_SECTION_PATTERNS = [
    r"^В\d+",  # В1, В1.2, ВК
    r"^ОВ\d+",  # ОВ1, ОВ2
    r"^Э\d+",  # ЭМ, ЭК, ЭГ, ЭО
    r"^АУ\d+",  # АУГПТ, АУПС
    r"^С\d+",  # СКС, СОУЭ
    r"^ГПТ",
    r"^ППА",
    r"^АС\d*",  # АСУД, АСУЭ
    r"^ТМ",
    r"^ХЦ",
    r"^ВК\d*",
]
_SECTION_RE = re.compile("|".join(_SECTION_PATTERNS), re.IGNORECASE)

# Ключевые слова для поиска заголовков колонок
_KEYWORDS: dict[str, list[str]] = {
    "type_mark": ["тип", "марка", "тип/марка"],
    "name": ["наименов", "наименование", "наимен"],
    "unit": ["ед.", "единиц", "изм", "измер"],
    "quantity": ["кол-во", "количество", "кол", "к-во"],
    "note": ["примеч", "прим"],
}

# Ключевые слова для отсевa мусора
_MERGE_KEYWORDS = ["итого", "всего", "примечание", "в том числе"]


# ====================================================================
# Публичные функции
# ====================================================================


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
    section_map = _detect_sections(df)

    # 4. Извлекаем данные
    df_items = _extract_items(df, col_map, section_map)

    # 5. Валидируем
    _validate_items(df_items)

    # 6. Конвертируем в SpecItem
    items = _to_spec_items(df_items, file_path.name)

    logger.info("Парсинг завершён: {} позиций", len(items))

    return items


# ====================================================================
# Внутренние функции
# ====================================================================


def _read_excel(
    file_path: str | Path,
    sheet_name: str | int = 0,
) -> pd.DataFrame:
    """Прочитать xlsx через openpyxl (data_only=True) → pandas DataFrame.

    Используем openpyxl напрямую, чтобы получить значения формул
    (data_only=True) и объединённые ячейки (merge_cells=True).

    Args:
        file_path: Путь к xlsx-файлу.
        sheet_name: Имя или индекс листа.

    Returns:
        DataFrame с прочитанными данными.

    Raises:
        SpecParseError: Если лист не найден.
    """
    try:
        wb = openpyxl.load_workbook(
            str(file_path),
            read_only=False,
            data_only=True,
        )
    except Exception as exc:
        raise SpecParseError(f"Не удалось открыть файл: {exc}") from exc

    # Находим нужный лист
    ws: openpyxl.worksheet.worksheet.Worksheet
    if isinstance(sheet_name, int):
        try:
            ws = wb.worksheets[sheet_name]
        except IndexError as err:
            wb.close()
            raise SpecParseError(
                f"Лист с индексом '{sheet_name}' не найден: {file_path}"
            ) from err
    else:
        if sheet_name not in wb.sheetnames:
            wb.close()
            raise SpecParseError(f"Лист '{sheet_name}' не найден: {file_path}")
        ws = wb[sheet_name]

    # Собираем данные из листа через ws.iter_rows()
    # Это позволяет обработать объединённые ячейки
    rows_data: list[list[Any]] = []
    for row in ws.iter_rows(
        min_row=1,
        max_row=ws.max_row,
        max_col=ws.max_column,
    ):
        rows_data.append([cell.value for cell in row])

    # Обработка объединённых ячеек: заполняем пустые ячейки
    # значением из первой ячейки диапазона
    if ws.merged_cells:
        for merged_range in ws.merged_cells.ranges:
            first_cell = ws.cell(
                row=merged_range.min_row,
                column=merged_range.min_col,
            ).value
            for row in range(merged_range.min_row, merged_range.max_row + 1):
                for col in range(merged_range.min_col, merged_range.max_col + 1):
                    r_idx = row - 1
                    c_idx = col - 1
                    if (
                        r_idx < len(rows_data)
                        and c_idx < len(rows_data[r_idx])
                        and (
                            rows_data[r_idx][c_idx] is None
                            or rows_data[r_idx][c_idx] == ""
                        )
                    ):
                        rows_data[r_idx][c_idx] = first_cell

    # Определяем максимальное количество колонок
    max_cols = max(len(r) for r in rows_data) if rows_data else 0

    # Заполняем короткие строки до max_cols
    for i, row in enumerate(rows_data):
        if len(row) < max_cols:
            rows_data[i] = list(row) + [""] * (max_cols - len(row))

    # Создаём DataFrame
    df = pd.DataFrame(rows_data)

    # Заменяем NaN на пустые строки для единообразной обработки
    df = df.fillna("")

    logger.debug("Прочитано {} строк, {} колонок", df.shape[0], df.shape[1])

    return df


def _detect_columns(df: pd.DataFrame) -> dict[str, int]:
    """Найти индексы колонок по ключевым словам в первых 20 строках.

    Алгоритм:
    1. Приоритет: физические колонки C (индекс 2) и D (индекс 3).
       Если заголовки совпадают — используем их.
    2. Fallback: ищем все колонки по ключевым словам.

    Args:
        df: DataFrame, прочитанный из Excel.

    Returns:
        dict с ключами: 'type_mark', 'name', 'unit', 'quantity', 'note'
        и значениями — индексы колонок (0-based).
        Ключ 'code' НЕ включается (колонка D не извлекается).

    Raises:
        SpecParseError: Если заголовки не распознаны.
    """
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

    # type_mark обязателен
    if "type_mark" not in col_map:
        raise SpecParseError("Не распознана структура таблицы СО")

    logger.debug("Определены колонки: {}", col_map)

    return col_map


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


def _detect_sections(df: pd.DataFrame) -> dict[int, str]:
    """Определить строки-разделы и вернуть маппинг индекс→название.

    Строка считается разделом, если:
    - Содержит текст, начинающийся с паттерна раздела
      (В1, ОВ2, ЭМ и т.д.).
    - ИЛИ не содержит число в колонке количества
      (пустая или 0) И содержит текст в колонке наименования.

    Args:
        df: DataFrame, прочитанный из Excel.

    Returns:
        dict[int, str]: ключ — индекс строки (0-based),
        значение — название секции.
        Пустой dict, если секций нет.
    """
    section_map: dict[int, str] = {}

    quantity_col: int | None = None

    # Ищем колонку количества в col_map (если доступна извне)
    # Для _detect_sections используем эвристику: ищем колонку
    # с числами
    for col in df.columns:
        if col in ("name", "Наименование", "наименование"):
            continue
        series = pd.to_numeric(df[col], errors="coerce")
        if series.notna().sum() > 0:
            quantity_col = col
            break

    for row_idx in range(1, len(df)):
        row = df.iloc[row_idx]
        row_text = ""

        # Собираем текст из всех колонок
        for col in df.columns:
            val = str(row[col]).strip()
            if val and val not in (row_text,):
                row_text += " " + val
        row_text = row_text.strip()

        # Проверяем по паттерну раздела (ищем в любом месте строки)
        if _SECTION_RE.search(row_text):
            # Извлекаем название секции
            section_name = row_text
            section_map[row_idx] = section_name
            logger.debug("Найден раздел на строке {}: {}", row_idx, section_name)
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
        'row_id', 'section', 'type_mark', 'name', 'unit',
        'quantity', 'note'.
    """
    # Извлекаем данные по найденным индексам
    data: dict[str, list[Any]] = {
        "row_id": [],
        "section": [],
        "type_mark": [],
        "name": [],
        "unit": [],
        "quantity": [],
        "note": [],
    }

    # Текущая секция для ffill
    current_section = ""

    # Пропускаем строку заголовка (индекс 0)
    for row_idx in range(1, len(df)):
        row = df.iloc[row_idx]

        # Обновляем текущую секцию
        if row_idx in section_map:
            current_section = section_map[row_idx]

        # Извлекаем значения
        type_mark = str(row.iloc[col_map["type_mark"]]).strip()
        name = str(row.iloc[col_map.get("name", col_map["type_mark"] + 1)]).strip()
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
        data["type_mark"].append(type_mark)
        data["name"].append(name)
        data["unit"].append(unit)
        data["quantity"].append(quantity_raw)
        data["note"].append(note)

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

    # 2. Строки с ключевыми словами-маркерами
    merge_mask = pd.Series(False, index=df.index)
    for col in ["section", "name", "note", "type_mark"]:
        if col in df.columns:
            merge_mask |= (
                df[col]
                .astype(str)
                .str.lower()
                .str.contains("|".join(_MERGE_KEYWORDS), na=False)
            )
    df = df[~merge_mask]

    # 3. Строки без type_mark и без name
    has_type = df["type_mark"].astype(str).str.strip().astype(bool)
    has_name = df["name"].astype(str).str.strip().astype(bool)
    df = df[has_type | has_name]

    # 4. Строки с quantity=0 и пустым name
    valid_qty = pd.Series(True, index=df.index)
    if "quantity" in df.columns:
        try:
            qty_nums = pd.to_numeric(df["quantity"], errors="coerce").fillna(0)
            valid_qty = (qty_nums > 0) | df["name"].astype(str).str.strip().astype(bool)
        except (ValueError, TypeError):
            pass
    df = df[valid_qty]

    return df.reset_index(drop=True)


def _validate_items(df: pd.DataFrame) -> None:
    """Базовая валидация перед конвертацией в SpecItem.

    Args:
        df: DataFrame с извлечёнными данными.

    Raises:
        SpecParseError: Если type_mark пустой или quantity не число.
    """
    # Проверяем type_mark
    empty_type = df["type_mark"].astype(str).str.strip().eq("")
    if empty_type.any():
        # Находим первую проблемную строку
        bad_row = df.loc[empty_type, "row_id"].iloc[0]
        raise SpecParseError(f"Колонка «Тип/Марка» пуста для строки {bad_row}")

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


def _to_spec_items(
    df: pd.DataFrame,
    source_sheet: str = "",
) -> list[SpecItem]:
    """Конвертировать DataFrame в list[SpecItem].

    Args:
        df: DataFrame с извлечёнными данными.
        source_sheet: Имя листа источника.

    Returns:
        Список SpecItem.
    """
    items: list[SpecItem] = []

    for _, row in df.iterrows():
        # row_id = df_index + 1 (Excel 1-based, pandas 0-based)
        row_id = int(row["row_id"])

        # Конвертируем quantity
        quantity_raw = row["quantity"]
        try:
            quantity = float(pd.to_numeric(quantity_raw, errors="coerce") or 0.0)
        except (ValueError, TypeError):
            quantity = 0.0

        item = SpecItem(
            row_id=row_id,
            section=str(row["section"]).strip(),
            code="",  # Колонка D не извлекается
            type_mark=str(row["type_mark"]).strip(),
            name=str(row["name"]).strip(),
            unit=str(row["unit"]).strip(),
            quantity=quantity,
            note=str(row["note"]).strip() if str(row["note"]).strip() else None,
            source_sheet=source_sheet,
        )
        items.append(item)

    return items
