"""Нормализатор позиций спецификации оборудования (СО).

Берёт list[SpecItem] от парсера и приводит данные к единому виду:
- clean_text() для всех текстовых полей
- restore_latin_homoglyphs() для type_mark (артикулы)
- find_unit() для канонических единиц измерения
- find_material() для извлечения материала
- find_diameter() для извлечения диаметра (DN)

Возвращает list[SpecItem] (новые объекты, исходные не изменяются).
"""

import re
from collections.abc import Sequence

from loguru import logger

from vor.models import SpecItem
from vor.references.loader import find_diameter, find_material, find_unit
from vor.utils.text import clean_text

# Кириллические двойники латиницы для восстановления артикулов.
# clean_text() безусловно меняет латиницу на кириллицу, поэтому
# в type_mark нужно уметь вернуть латинское написание.
_CYR_TO_LAT: dict[str, str] = {
    "А": "A",
    "В": "B",
    "Е": "E",
    "К": "K",
    "М": "M",
    "Н": "H",
    "О": "O",
    "Р": "P",
    "С": "C",
    "Т": "T",
    "У": "Y",
    "Х": "X",
    "а": "a",
    "е": "e",
    "к": "k",
    "м": "m",
    "н": "h",
    "о": "o",
    "р": "p",
    "с": "c",
    "у": "y",
    "х": "x",
}

# Слово без пробелов (дефисные артикулы остаются одним словом)
_WORD = re.compile(r"\S+")
# Латинские буквы, встречающиеся в токене
_LATIN = re.compile(r"[a-zA-Z]")
# Кириллические буквы, встречающиеся в токене
_CYRILLIC = re.compile(r"[а-яА-Я]")


def normalize_items(items: Sequence[SpecItem]) -> list[SpecItem]:
    """Нормализовать список позиций спецификации.

    Приводит все поля к единому виду:
    - clean_text() для всех текстовых полей
    - find_unit() для единиц измерения
    - find_material() для извлечения материала
    - find_diameter() для извлечения диаметра

    Args:
        items: Список SpecItem от парсера.

    Returns:
        Список нормализованных SpecItem (новые объекты).
    """
    return [normalize_item(item) for item in items]


def normalize_item(item: SpecItem) -> SpecItem:
    """Нормализовать одну позицию спецификации.

    Создаёт новый SpecItem с приведёнными полями.
    Исходный item не изменяется.

    Args:
        item: Исходная позиция спецификации.

    Returns:
        Новый SpecItem с нормализованными полями.
    """
    cleaned = _normalize_text_fields(item)
    material, diameter = _extract_material_and_diameter(
        cleaned["type_mark"], cleaned["name"]
    )
    unit = _normalize_unit(cleaned["unit"])

    return SpecItem(
        row_id=item.row_id,
        section=cleaned["section"],
        category=item.category,
        code=cleaned["code"],
        material=material,
        diameter=diameter,
        type_mark=cleaned["type_mark"],
        name=cleaned["name"],
        unit=unit,
        quantity=item.quantity,
        note=cleaned["note"],
        source_sheet=item.source_sheet,
    )


def _normalize_text_fields(item: SpecItem) -> dict:
    """Применить clean_text() ко всем текстовым полям.

    Args:
        item: Исходная позиция спецификации.

    Returns:
        dict с очищенными значениями: section, code, type_mark, name, unit, note.
    """
    return {
        "section": clean_text(item.section),
        "code": clean_text(item.code),
        "type_mark": restore_latin_homoglyphs(clean_text(item.type_mark)),
        "name": restore_latin_homoglyphs(clean_text(item.name)),
        "unit": clean_text(item.unit),
        "note": clean_text(item.note) if item.note else None,
    }


def restore_latin_homoglyphs(text: str | None) -> str:
    """Восстановить латиницу в mixed-script токенах (type_mark).

    clean_text() заменяет латинские буквы на кириллические двойники
    (см. normalize_homoglyphs). Для артикулов это разрушает написание
    ("Hydro-ME" → "Нуdrо-МЕ"). Функция делает обратную замену, но
    только для слов, где есть латиница и все кириллические буквы
    являются визуальными двойниками латиницы.

    Чистая кириллица ("Труба", "соединения") не затрагивается.

    Args:
        text: Исходная строка (обычно type_mark).

    Returns:
        Строка с восстановленной латиницей в артикулах.

    Examples:
        >>> restore_latin_homoglyphs("Нуdrо-МЕ 5 СRVE")
        'Hydro-ME 5 CRVE'
        >>> restore_latin_homoglyphs("Труба ⌀100")
        'Труба ⌀100'
    """
    if not text:
        return ""

    def _restore_word(match: re.Match[str]) -> str:
        word = match.group(0)
        if not _LATIN.search(word):
            return word

        def _restore_segment(segment: str) -> str:
            cyrillic = _CYRILLIC.findall(segment)
            if cyrillic and all(ch in _CYR_TO_LAT for ch in cyrillic):
                return "".join(_CYR_TO_LAT.get(ch, ch) for ch in segment)
            return segment

        return "-".join(_restore_segment(part) for part in word.split("-"))

    return _WORD.sub(_restore_word, text)


def _normalize_unit(unit: str) -> str:
    """Привести единицу измерения к каноническому виду.

    Использует find_unit() из vor.references.loader.
    Если не найдено — возвращает исходную unit.

    Args:
        unit: Исходная единица измерения.

    Returns:
        Каноническое название единицы или исходное значение.
    """
    canonical = find_unit(unit)
    if canonical is None:
        logger.warning("Единица измерения не найдена: {}", unit)
    return canonical or unit


def _extract_material_and_diameter(
    type_mark: str, name: str
) -> tuple[str | None, int | None]:
    """Извлечь материал и диаметр из type_mark + name.

    Объединяет поля через пробел и ищет material и diameter отдельно.

    Args:
        type_mark: Тип/марка позиции.
        name: Наименование позиции.

    Returns:
        tuple(material, diameter) — может быть (None, None).
    """
    combined = f"{type_mark} {name}"
    material = find_material(combined)
    diameter = find_diameter(combined)

    # type_mark часто — ГОСТ/бренд, а материал только в name.
    if material is None:
        material = find_material(name)

    if material is None:
        logger.warning("Материал не найден: {}", combined)
    if diameter is None:
        logger.warning("Диаметр не найден: {}", combined)

    return material, diameter
