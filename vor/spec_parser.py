"""Парсер спецификаций оборудования (СО).

Читает Excel-файлы (.xlsx) спецификаций оборудования, определяет
структуру таблицы, извлекает позиции в унифицированный формат
list[SpecItem].

Правила извлечения:
- Колонка C либо позиционная колонка — тип/марка.
- Колонка D (код обозначения) — извлекается, если распознана.
  Поддерживается позиционная схема ГОСТ 21.110 (A — №/раздел,
  B — наименование, C — тип/марка, D — код, E — изготовитель,
  F — единица, G — количество).
- row_id (номер строки в Excel) — сохраняется для прослеживаемости.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd
from loguru import logger

from vor.exceptions import SpecParseError
from vor.models import SpecItem
from vor.references.loader import find_unit, load_spec_layouts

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

# Помещение (например, С.П1.01.036 / СП1.01.036)
_ROOM_RE = re.compile(r"^с\.?\s*п?\s*\d", re.IGNORECASE)
# Помещение в примечании: «в пом. С.П2.15.1», «С.П2.15.112»
_NOTE_ROOM_RE = re.compile(
    r"(?:в\s*)?пом\.?\s*([СC]\.?\s*[ПP]\.?\s*[\d.]+(?:[.\-]\d+)*)",
    re.IGNORECASE,
)
_ROOM_TOKEN_RE = re.compile(
    r"\b([СC]\.?\s*[ПP]\.?\s*\d+(?:[.\-]\d+)*)",
    re.IGNORECASE,
)


def _extract_room(text: str | None) -> str | None:
    """Извлечь помещение из примечания.

    Args:
        text: Примечание («в пом. С.П2.15.1», «С.П2.15.112»).

    Returns:
        Помещение или None.
    """
    if not text:
        return None
    match = _NOTE_ROOM_RE.search(text) or _ROOM_TOKEN_RE.search(text)
    if not match:
        return None
    return re.sub(r"\s+", "", match.group(1)).replace("C", "С").replace("P", "П")


# Форматные символы (LRM/RLM/изоляты), которые Excel вставляет в текст.
_FORMAT_CHARS = "\u200b\u200c\u200d\u200e\u200f\u202a\u202b\u202c\u202d\u202e\ufeff"

# Метаданные шапки СО: сколько строк читать и на сколько ячеек
# вправо искать значение подписи.
_META_SCAN_ROWS = 3
_META_LOOKAHEAD = 3

# Ревизия по умолчанию, если штамп ревизии в СО отсутствует.
DEFAULT_SPEC_REVISION = "РЕВ. 01"

# Универсальный признак системы: «В1», «К1», «ОВ2», «В3.3.1».
_SYSTEM_RE = re.compile(r"^[А-ЯЁA-Z]{1,4}\d", re.IGNORECASE)

# Категории (разделы) СО → канонические блоки ВОР.
# Ключи — в нижнем регистре, сравнение по startswith: строка-заголовок
# может содержать дополнительные значения из соседних колонок.
_CATEGORIES: dict[str, str] = {
    "оборудование": "Оборудование",
    "трубопроводная арматура": "Арматура и КИП",
    "водомерные узлы": "Арматура и КИП",
    "трубопроводы": "Трубопроводы",
    "тепловая изоляция": "Тепловая изоляция трубопроводов",
    "конструкции теплоизоляционные": "Тепловая изоляция трубопроводов",
    "санитарные приборы": "Санитарные приборы",
    "соединительные детали трубопроводов": "Арматура и КИП",
    "соединительные детали трубопровода": "Арматура и КИП",
}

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

# Границы слов обязательны: иначе "итого" ловит "сшитого"
# (PE-Xa-трубы отбрасывались как строка-итог).
_MERGE_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(k) for k in _MERGE_KEYWORDS) + r")\b",
    re.IGNORECASE,
)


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
