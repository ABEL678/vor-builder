"""Группировщик позиций спецификации.

Объединяет SpecItem в WorkItem (позиции ВОР) по ключу:
(block, section, type_mark.lower(), material, diameter, unit).

Применяет коэффициент запаса 7% только для труб и воздуховодов.
Поглощает изоляцию в трубы (замечание №3 заказчика).

Поток:
    spec_parser -> normalizer -> classifier -> grouper -> name_generator -> ...

Пример:
    from vor.grouper import group_items

    work_items = group_items(classified_items, "ВК")
"""

from collections import defaultdict

from loguru import logger

from vor.models import Discipline, SpecItem, WorkItem, WorkType

# Коэффициент запаса для группировки (только для труб/воздуховодов)
QUANTITY_COEFF = 1.07

# Блоки, к которым применяется коэффициент 7%
_QUANTITY_COEFF_BLOCKS = ("Трубопроводы", "Воздуховоды")

# Маппинг блока на тип работ
_BLOCK_TO_WORK_TYPE: dict[str, WorkType] = {
    "Трубопроводы": WorkType.MONTAGE,
    "Фитинги и соединители": WorkType.MONTAGE,
    "Арматура и КИП": WorkType.INSTALLATION,
    "Тепловая изоляция трубопроводов": WorkType.MONTAGE,
    "Крепёж и подвески": WorkType.MONTAGE,
    "Оборудование": WorkType.INSTALLATION,
}

# Подстроки для определения окожушки (не поглощается)
_DUCT_COVER_PATTERNS = ("окожуш", "кожух")


def group_items(items: list[SpecItem], discipline: str) -> list[WorkItem]:
    """Группировать SpecItem в WorkItem.

    Группирует по (block, section, type_mark.lower(), material, diameter, unit).
    Применяет коэффициент 7% только для труб/воздуховодов.
    Поглощает изоляцию в трубы (замечание №3 заказчика).

    Args:
        items: Список классифицированных SpecItem.
        discipline: Код дисциплины (напр. "ВК").

    Returns:
        Список WorkItem (позиции ВОР), сохранён порядок по min row_id.
    """
    if not items:
        logger.info("group_items: пустой список, пропуск")
        return []

    discipline_map = {d.value: d for d in Discipline}
    disc_enum = discipline_map.get(discipline, Discipline.ВК)

    logger.info("Группировка: {} позиций, дисциплина={}", len(items), discipline)

    # 1. Группировка по ключу
    groups: dict[tuple, list[SpecItem]] = defaultdict(list)
    for item in items:
        key = _group_key(item)
        groups[key].append(item)

    logger.info("Сгруппировано в {} групп", len(groups))

    # 2. Поглощение изоляции в трубы
    groups, has_insulation_keys = _absorb_insulation(groups)

    # 3. Создание WorkItem из каждой группы
    work_items: list[WorkItem] = []
    for key, group_items_list in groups.items():
        has_insulation = key in has_insulation_keys
        work_item = _create_work_item(
            group_items_list,
            disc_enum,
            key[0],
            key[5],
            has_insulation,
            key[2],
            key[3],
            key[4],
            group_items_list[0].name,
        )
        if work_item is None:
            continue
        work_items.append(work_item)

    # 4. Сортировка по min row_id (сохранение порядка СО)
    work_items.sort(key=lambda wi: min(wi.source_row_ids))

    logger.info("Группировка завершена: {} WorkItem", len(work_items))

    return work_items


def _group_key(item: SpecItem) -> tuple:
    """Сформировать ключ группировки.

    Args:
        item: SpecItem.

    Returns:
        Кортеж (block, section, type_mark_lower, material, diameter, unit).
    """
    return (
        item.block or "",
        item.section,
        item.type_mark.lower(),
        item.material,
        item.diameter,
        item.unit,
    )


def _absorb_insulation(
    groups: dict[tuple, list[SpecItem]],
) -> tuple[dict[tuple, list[SpecItem]], set[tuple]]:
    """Поглотить изоляцию в трубы (замечание №3).

    Привязка по diameter: изоляция ⌀50 поглощается трубами ⌀50.
    Если для диаметра нет труб — изоляция остаётся отдельной строкой.
    Окожушка не поглощается.

    Args:
        groups: Словарь группировки {key: [SpecItem]}.

    Returns:
        Кортеж (обновлённый словарь групп, набор ключей труб с изоляцией).
    """
    insulation_by_diameter: dict[int, list[tuple]] = defaultdict(list)
    pipes_by_diameter: dict[int, list[tuple]] = defaultdict(list)

    for key, group_list in groups.items():
        block = key[0]
        diameter = key[4]

        if diameter is None:
            continue

        if block == "Тепловая изоляция трубопроводов" and not _is_duct_cover(
            group_list
        ):
            insulation_by_diameter[diameter].append(key)

        if block == "Трубопроводы":
            pipes_by_diameter[diameter].append(key)

    has_insulation_keys: set[tuple] = set()

    for diameter, ins_keys in insulation_by_diameter.items():
        pipe_keys = pipes_by_diameter.get(diameter, [])
        if not pipe_keys:
            continue

        for pipe_key in pipe_keys:
            has_insulation_keys.add(pipe_key)

        for ins_key in ins_keys:
            del groups[ins_key]

        logger.info(
            "Поглощение изоляции: diameter=DN%s, труб=%d, изоляций=%d",
            diameter,
            len(pipe_keys),
            len(ins_keys),
        )

    return groups, has_insulation_keys


def _is_duct_cover(items: list[SpecItem]) -> bool:
    """Проверить, является ли группа окожушкой.

    Args:
        items: Список SpecItem в группе.

    Returns:
        True если это окожушка (не поглощается).
    """
    for item in items:
        text = f"{item.type_mark} {item.name}".lower()
        for pattern in _DUCT_COVER_PATTERNS:
            if pattern in text:
                return True
    return False


def _create_work_item(
    items: list[SpecItem],
    discipline: Discipline,
    block: str,
    unit: str,
    has_insulation: bool = False,
    type_mark: str | None = None,
    material: str | None = None,
    diameter: int | None = None,
    name: str | None = None,
) -> WorkItem | None:
    """Создать WorkItem из группы SpecItem.

    Args:
        items: Список SpecItem в группе.
        discipline: Дисциплина.
        block: Блок ВОР.
        unit: Единица измерения.
        has_insulation: Изоляция в составе монтажа.
        type_mark: Тип/марка из первого SpecItem.
        material: Канонический материал.
        diameter: Канонический DN в мм.
        name: Полное наименование из первого SpecItem.

    Returns:
        Сформированный WorkItem.
    """
    # Пропускаем позиции с пустым block
    if not block:
        source_row_ids = [item.row_id for item in items]
        logger.debug(
            "Пропущена позиция: block не определён, row_ids=%s",
            source_row_ids,
        )
        return None

    source_row_ids = [item.row_id for item in items]
    quantity = sum(item.quantity for item in items)

    # 7% только для труб и воздуховодов
    if block in _QUANTITY_COEFF_BLOCKS:
        quantity *= QUANTITY_COEFF

    work_type = _BLOCK_TO_WORK_TYPE.get(block, WorkType.MONTAGE)

    return WorkItem(
        source_row_ids=source_row_ids,
        discipline=discipline,
        block=block,
        system=items[0].section,
        work_name="",
        unit=unit,
        quantity=round(quantity, 2),
        work_type=work_type,
        is_pnr=False,
        is_complex=False,
        has_insulation=has_insulation,
        type_mark=type_mark,
        name=name or "",
        material=material,
        diameter=diameter,
    )


def _determine_work_type(block: str) -> WorkType:
    """Определить тип работ по блоку.

    Args:
        block: Каноническое название блока.

    Returns:
        WorkType.
    """
    return _BLOCK_TO_WORK_TYPE.get(block, WorkType.MONTAGE)
