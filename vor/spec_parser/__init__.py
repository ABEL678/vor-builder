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

from vor.spec_parser.columns import (
    _clean_text,
    _detect_columns,
    _detect_columns_positional,
    _find_col_by_keywords,
    _is_numeric_value,
    _looks_like_system_section,
)
from vor.spec_parser.constants import (
    _CATEGORIES,
    _FORMAT_CHARS,
    _KEYWORDS,
    _MERGE_KEYWORDS,
    _MERGE_RE,
    _META_LOOKAHEAD,
    _META_SCAN_ROWS,
    _SECTION_PATTERNS,
    _SECTION_RE,
    _SYSTEM_RE,
    DEFAULT_SPEC_REVISION,
)
from vor.spec_parser.excel import _read_excel
from vor.spec_parser.items import (
    _extract_items,
    _filter_items,
    _to_spec_items,
    _validate_items,
)
from vor.spec_parser.meta import (
    _clean_cell_text,
    _extract_meta_from_row,
    _is_meta_label,
    _next_cell_value,
    _normalize_meta_date,
    _value_below,
    parse_spec_meta,
)
from vor.spec_parser.parser import parse_spec, parse_spec_sheet
from vor.spec_parser.rooms import (
    _NOTE_ROOM_RE,
    _ROOM_RE,
    _ROOM_TOKEN_RE,
    _extract_room,
)
from vor.spec_parser.sections import _detect_sections

__all__ = [
    "DEFAULT_SPEC_REVISION",
    "parse_spec",
    "parse_spec_meta",
    "parse_spec_sheet",
    "_CATEGORIES",
    "_FORMAT_CHARS",
    "_KEYWORDS",
    "_MERGE_KEYWORDS",
    "_MERGE_RE",
    "_META_LOOKAHEAD",
    "_META_SCAN_ROWS",
    "_NOTE_ROOM_RE",
    "_ROOM_RE",
    "_ROOM_TOKEN_RE",
    "_SECTION_PATTERNS",
    "_SECTION_RE",
    "_SYSTEM_RE",
    "_clean_cell_text",
    "_clean_text",
    "_detect_columns",
    "_detect_columns_positional",
    "_detect_sections",
    "_extract_items",
    "_extract_meta_from_row",
    "_extract_room",
    "_filter_items",
    "_find_col_by_keywords",
    "_is_meta_label",
    "_is_numeric_value",
    "_looks_like_system_section",
    "_next_cell_value",
    "_normalize_meta_date",
    "_read_excel",
    "_to_spec_items",
    "_validate_items",
    "_value_below",
]
