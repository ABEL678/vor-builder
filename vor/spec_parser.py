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
from vor.references.loader import find_unit, load_spec_layouts, load_units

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


def _is_header_row(row_vals: list) -> bool:
    """Проверить, является ли строка шапочной/секционной.

    Строка считается шапочной, если:
    - Больше 50% ячеек пустые (типично для секций, где заполнена
      только первая колонка).
    - ИЛИ ячейка содержит ключевые слова заголовков колонок.

    Args:
        row_vals: Список значений строки.

    Returns:
        True если строка — шапка/секция, False если данные.
    """
    if not row_vals:
        return True

    total = len(row_vals)
    empty_count = sum(1 for v in row_vals if v is None or str(v).strip() == "")
    # Больше 50% пустых — шапка/секция
    if empty_count / total > 0.5:
        return True

    # Проверяем ключевые слова заголовков
    header_keywords = [
        "наименован", "ед.", "единиц", "изм", "кол-во", "количество",
        "к-во", "примеч", "тип", "марка",
    ]
    for v in row_vals:
        if v is None:
            continue
        text = str(v).lower().strip()
        if text in header_keywords:
            return True
        for kw in header_keywords:
            if kw in text:
                return True

    return False


def _is_clean_number(value) -> bool:
    """Проверить, является ли значение "чистым" числом.

    Чистое число — это число без букв, без длинных текстов.
    Не считается чистым числом: "В1", "1080А", "1,5 м" и т.п.

    Args:
        value: Значение ячейки.

    Returns:
        True если значение — чистое число.
    """
    if value is None:
        return False
    text = str(value).strip()
    if not text:
        return False
    # Проверяем, что значение — только цифры, точки, запятые, минус
    if not re.match(r"^-?[\d.,\s]+$", text):
        return False
    # Проверяем, что после очистки от разделителей — это число
    cleaned = text.replace(",", ".").replace(" ", "")
    try:
        float(cleaned)
        return True
    except ValueError:
        return False


def _detect_columns(df: pd.DataFrame) -> dict[str, int]:
    """Определить индексы колонок name, unit, quantity по содержимому.

    Алгоритм (порядок приоритетов):
    1. YAML override — если load_spec_layouts() вернул dict с нужными
       ключами, используем его и возвращаем сразу.
    2. Контент-базированное определение:
       - Пропускаем шапочные/секционные строки (больше 50% пустых,
         или содержат ключевые слова заголовков).
       - unit: колонка, где >=50% непустых значений точно совпадают
         с canonical/aliases из справочника единиц (окно 30 строк,
         начиная с индекса 1 — пропуск заголовка).
       - quantity: колонка, где >=60% непустых значений — "чистые" числа
         (pd.to_numeric, errors='coerce' != NaN, без букв и длинных текстов),
         при этом колонка НЕ является номерной (1,2,3... последовательные
         целые). (окно 30 строк, начиная с индекса 1).
       - name: из оставшихся колонок — максимум уникальных значений
         (окно 50 строк, начиная с индекса 1). При равенстве — левая.
       - type_mark: из оставшихся колонок — если медианная длина < 15,
         берём её. Иначе type_mark = name.
    3. Error handling: если unit или quantity не найдены —
       SpecParseError с понятным текстом.

    Args:
        df: DataFrame, прочитанный из Excel.

    Returns:
        dict с ключами: 'type_mark', 'name', 'unit', 'quantity', 'note'
        и значениями — индексы колонок (0-based).

    Raises:
        SpecParseError: Если не найдена обязательная колонка unit/quantity.
    """
    # --- ШАГ 1: YAML override ---
    yaml_layout = load_spec_layouts()
    if yaml_layout is not None:
        required = {"type_mark", "name", "unit", "quantity"}
        if required.issubset(yaml_layout.keys()):
            col_map = dict(yaml_layout)
            logger.debug("Используем YAML-раскладку: {}", col_map)
            return col_map

    n_rows = len(df)
    n_cols = df.shape[1]
    if n_cols == 0:
        raise SpecParseError("Таблица пуста: нет колонок")

    # Загружаем справочник единиц для точного совпадения
    units_ref = load_units()
    unit_aliases: set[str] = set()
    for info in units_ref.values():
        unit_aliases.add(info["canonical"].lower().strip())
        for alias in info.get("aliases", []):
            unit_aliases.add(alias.lower().strip())

    # Определяем шапочные строки (до 50 строк — max окна)
    header_mask: list[bool] = []  # True = шапка, False = данные
    mask_limit = min(50, n_rows)
    for row_idx in range(mask_limit):
        row_vals = df.iloc[row_idx].tolist()
        header_mask.append(_is_header_row(row_vals))

    # Окно для unit/quantity: 30 строк
    unit_qty_end = min(30, n_rows)
    # Окно для name/type_mark: 50 строк
    name_window_limit = min(50, n_rows)

    # --- 2a. Считаем unit_score для каждой колонки ---
    # Точное совпадение с canonical/aliases (не partial match!)
    # Пропускаем шапочные строки
    unit_scores: dict[int, float] = {}
    for col_idx in range(n_cols):
        window = df.iloc[:unit_qty_end, col_idx]
        # Фильтруем шапочные строки и пустые
        filtered = [
            str(v).strip()
            for i, v in enumerate(window)
            if not header_mask[i] and str(v).strip()
        ]
        if len(filtered) == 0:
            continue
        match_count = sum(1 for v in filtered if v.lower() in unit_aliases)
        unit_scores[col_idx] = match_count / len(filtered)

    # --- 2b. Считаем qty_score для каждой колонки ---
    # Пропускаем шапочные строки и не-числовые значения
    qty_scores: dict[int, float] = {}
    for col_idx in range(n_cols):
        window = df.iloc[:unit_qty_end, col_idx]
        # Фильтруем шапочные строки
        non_empty = [
            v
            for i, v in enumerate(window)
            if not header_mask[i] and v is not None and str(v).strip()
        ]
        if len(non_empty) == 0:
            continue
        # Для quantity считаем только "чистые" числа
        clean_count = sum(1 for v in non_empty if _is_clean_number(v))
        qty_scores[col_idx] = clean_count / len(non_empty)

    # --- 2c. Исключаем номерные колонки из quantity ---
    # Номерная колонка: содержит последовательные целые 1,2,3,...,n
    numeric_cols: set[int] = set()
    for col_idx in list(qty_scores.keys()):
        score = qty_scores[col_idx]
        if score < 0.60:
            continue
        window = df.iloc[:unit_qty_end, col_idx]
        non_empty = [
            v
            for i, v in enumerate(window)
            if not header_mask[i] and v is not None and str(v).strip()
        ]
        if len(non_empty) == 0:
            continue
        numeric_vals = pd.Series(pd.to_numeric(non_empty, errors="coerce"))
        if numeric_vals.isna().any():
            continue
        # Проверяем, что все значения — целые числа
        int_vals = numeric_vals.astype(int)
        all_int = (numeric_vals == int_vals.astype(float)).all()
        if not all_int:
            continue
        # Проверяем, что это последовательность 1,2,3,...,n
        sorted_vals = sorted(int_vals.tolist())
        expected = list(range(1, len(sorted_vals) + 1))
        if sorted_vals == expected:
            # Это номерная колонка — исключаем из quantity
            del qty_scores[col_idx]
            numeric_cols.add(col_idx)

    # --- 2d. Выбираем unit-колонку (>=50%, макс score, левая при равенстве) ---
    unit_col: int | None = None
    unit_candidates = [
        (idx, score)
        for idx, score in unit_scores.items()
        if score >= 0.50
    ]
    if unit_candidates:
        unit_candidates.sort(key=lambda x: (-x[1], x[0]))
        unit_col = unit_candidates[0][0]

    if unit_col is None:
        raise SpecParseError("Не найдена колонка: unit")

    # --- 2e. Выбираем quantity-колонку (>=60%, макс score, левая при равенстве, не unit) ---
    quantity_col: int | None = None
    qty_candidates = [
        (idx, score)
        for idx, score in qty_scores.items()
        if score >= 0.60 and idx != unit_col
    ]
    if qty_candidates:
        qty_candidates.sort(key=lambda x: (-x[1], x[0]))
        quantity_col = qty_candidates[0][0]

    if quantity_col is None:
        raise SpecParseError("Не найдена колонка: quantity")

    # --- 2f. Выбираем name-колонку (макс уникальных, левая при равенстве) ---
    # Исключаем номерные колонки из name_candidates
    name_col: int | None = None
    used = {unit_col, quantity_col}
    name_candidates: list[tuple[int, int]] = []  # (unique_count, col_idx)
    name_window_limit = min(50, n_rows)
    for col_idx in range(n_cols):
        if col_idx in used or col_idx in numeric_cols:
            continue
        window = df.iloc[:name_window_limit, col_idx]
        # Пропускаем шапочные строки
        non_empty = [
            str(v).strip()
            for i, v in enumerate(window)
            if not header_mask[i] and v is not None and str(v).strip()
        ]
        unique_count = len(set(non_empty))
        if unique_count > 0:
            name_candidates.append((unique_count, col_idx))

    if name_candidates:
        name_candidates.sort(key=lambda x: (-x[0], x[1]))
        name_col = name_candidates[0][1]
        # Если median_len < 15 — это type_mark, а не name.
        # Ищем name среди оставшихся с большей median_len.
        if name_col is not None:
            window = df.iloc[:name_window_limit, name_col]
            non_empty = [
                str(v).strip()
                for i, v in enumerate(window)
                if not header_mask[i] and v is not None and str(v).strip()
            ]
            if len(non_empty) > 0:
                median_len = pd.Series(non_empty).str.len().median()
                if median_len < 15:
                    # Это type_mark, ищем name среди remaining с median_len >= 15
                    name_col = None
                    for _unique_count, col_idx in name_candidates:
                        if col_idx == name_col:
                            continue
                        w = df.iloc[:name_window_limit, col_idx]
                        ne = [
                            str(v).strip()
                            for i, v in enumerate(w)
                            if not header_mask[i] and v is not None and str(v).strip()
                        ]
                        if len(ne) > 0:
                            ml = pd.Series(ne).str.len().median()
                            if ml >= 15:
                                name_col = col_idx
                                break
                    # Если не нашли name с median_len >= 15 — берём
                    # колонку с наибольшим unique_count (fallback)
                    if name_col is None:
                        name_col = name_candidates[0][1]

    # --- 2g. Выбираем type_mark ---
    # Из оставшихся колонок (не unit, не quantity, не name, не номерные)
    # Исключаем секционные колонки (содержат паттерны В1, ОВ2 и т.д.)
    type_mark_col: int | None = None
    remaining = [
        i for i in range(n_cols)
        if i not in {unit_col, quantity_col, name_col} and i not in numeric_cols
    ]
    for col_idx in remaining:
        window = df.iloc[:name_window_limit, col_idx]
        non_empty = [
            str(v).strip()
            for i, v in enumerate(window)
            if not header_mask[i] and v is not None and str(v).strip()
        ]
        if len(non_empty) == 0:
            continue
        # Исключаем секционные колонки (содержат паттерны разделов)
        text = pd.Series(non_empty)
        if _SECTION_RE.search(text.iloc[0] if len(text) > 0 else ""):
            continue
        # Проверяем, что большинство значений НЕ являются секционными
        section_count = sum(1 for v in non_empty if _SECTION_RE.search(str(v)))
        if section_count > len(non_empty) * 0.5:
            continue
        lengths = text.str.len()
        median_len = lengths.median()
        if median_len < 15:
            type_mark_col = col_idx
            break

    # Если short колонка не найдена — type_mark = name
    if type_mark_col is None and name_col is not None:
        type_mark_col = name_col

    # --- Собираем результат ---
    col_map: dict[str, int] = {}
    if type_mark_col is not None:
        col_map["type_mark"] = type_mark_col
    if name_col is not None:
        col_map["name"] = name_col
    col_map["unit"] = unit_col
    col_map["quantity"] = quantity_col

    logger.debug("Определены колонки: {}", col_map)

    return col_map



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

        # --- ПРОВЕРКА: пропускаем секции и мусор ---
        # Проверяем type_mark: если пустой — пропускаем
        if not type_mark:
            logger.debug("Пропущена строка {} (пустой type_mark)", row_idx)
            continue

        # Проверяем unit: если пустой или не найден в справочнике — пропускаем
        if not unit or not find_unit(unit):
            logger.debug("Пропущена строка {} (невалидный unit: {})", row_idx, unit)
            continue

        # Проверяем quantity: если не число — пропускаем
        try:
            qty_val = pd.to_numeric(str(quantity_raw).strip(), errors="coerce")
            if pd.isna(qty_val):
                logger.debug("Пропущена строка {} (невалидный quantity: {})", row_idx, quantity_raw)
                continue
        except (ValueError, TypeError):
            logger.debug("Пропущена строка {} (невалидный quantity: {})", row_idx, quantity_raw)
            continue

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
        SpecParseError: Если quantity не число.
    """
    # type_mark может быть пустым если name не пустой — это допустимо
    # (в реальных СО иногда нет типа/марки, но есть наименование)
    empty_type = df["type_mark"].astype(str).str.strip().eq("")
    has_name = df["name"].astype(str).str.strip().ne("")
    # Ошибка только если type_mark пустой И name тоже пустой
    both_empty = empty_type & ~has_name
    if both_empty.any():
        bad_row = df.loc[both_empty, "row_id"].iloc[0]
        raise SpecParseError(
            f"Колонки «Тип/Марка» и «Наименование» пусты для строки {bad_row}"
        )

    # Проверяем quantity (игнорируем секционные/шапочные строки)
    if "quantity" in df.columns:
        qty_series = pd.to_numeric(df["quantity"], errors="coerce")
        # Игнорируем: пустые quantity, и строки где type_mark пустой
        # (это секционные/шапочные строки)
        empty_type = df["type_mark"].astype(str).str.strip().eq("")
        is_section = df["quantity"].astype(str).apply(
            lambda x: bool(_SECTION_RE.search(str(x).strip()))
        )
        # Игнорир��ем строки где quantity == type_mark (секционные строки
        # где текст скопирован во все колонки)
        qty_equals_type = (
            df["quantity"].astype(str).str.strip()
            == df["type_mark"].astype(str).str.strip()
        )
        is_text_qty = (
            qty_series.isna()
            & df["quantity"].astype(str).str.strip().ne("")
        )
        # Ошибка только если quantity — нечисловое, type_mark не пустой,
        # и это НЕ секция, и quantity != type_mark
        invalid_qty = (
            is_text_qty & ~empty_type & ~is_section & ~qty_equals_type
        )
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
