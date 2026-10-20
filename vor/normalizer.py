"""Нормализатор позиций спецификации оборудования (СО).

Берёт list[SpecItem] от парсера и приводит данные к единому виду:
- clean_text() для всех текстовых полей
- find_unit() для канонических единиц измерения
- find_material() для извлечения материала
- find_diameter() для извлечения диаметра (DN)

Возвращает list[SpecItem] (новые объекты, исходные не изменяются).
"""

from collections.abc import Sequence

from loguru import logger

from vor.models import SpecItem
from vor.references.loader import find_diameter, find_material, find_unit
from vor.utils.text import clean_text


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
        "type_mark": clean_text(item.type_mark),
        "name": clean_text(item.name),
        "unit": clean_text(item.unit),
        "note": clean_text(item.note) if item.note else None,
    }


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

    if material is None:
        logger.warning("Материал не найден: {}", combined)
    if diameter is None:
        logger.warning("Диаметр не найден: {}", combined)

    return material, diameter
