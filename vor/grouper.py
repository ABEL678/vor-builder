"""Группировщик позиций спецификации.

Объединяет SpecItem в WorkItem (позиции ВОР) по ключу:
(block, section, type_mark.lower(), material, diameter, unit, name.lower()).
Группируются только подряд идущие позиции — так source_row_ids
каждой WorkItem остаётся непрерывным (порядок как в СО).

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
_QUANTITY_COEFF_BLOCKS = ("Воздуховоды",)

# Маппинг блока на тип работ
_BLOCK_TO_WORK_TYPE: dict[str, WorkType] = {
    "Оборудование": WorkType.MONTAGE,
    "Арматура и КИП": WorkType.INSTALLATION,
    "Трубопроводы": WorkType.MONTAGE,
    "Тепловая изоляция трубопроводов": WorkType.MONTAGE,
    "Санитарные приборы": WorkType.INSTALLATION,
    "Отопительные приборы": WorkType.INSTALLATION,
    "Воздуховоды": WorkType.MONTAGE,
    "Воздухораспределители": WorkType.INSTALLATION,
    "Тепловая изоляция воздуховодов": WorkType.MONTAGE,
    "Огнезащита": WorkType.MONTAGE,
    "Извещатели": WorkType.INSTALLATION,
    "Оповещатели": WorkType.INSTALLATION,
    "Датчики и КИП": WorkType.INSTALLATION,
    "Приборы и шкафы": WorkType.MONTAGE,
    "Кабельные линии": WorkType.MONTAGE,
    "Осветительные приборы": WorkType.INSTALLATION,
    "Щиты и шкафы": WorkType.MONTAGE,
    "Электрооборудование": WorkType.MONTAGE,
    "Электроустановочные изделия": WorkType.INSTALLATION,
}

# Подстроки для определения окожушки (не поглощается)
_DUCT_COVER_PATTERNS = ("окожуш", "кожух")


def group_items(items: list[SpecItem], discipline: str) -> list[WorkItem]:
    """Группировать SpecItem в WorkItem.

    Группирует только подряд идущие позиции с ключом
    (block, section, type_mark.lower(), material, diameter, unit,
    name.lower()). При смене ключа начинается новая группа.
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

    # 1. Группировка: только подряд идущие items с одинаковым ключом.
    #    При смене ключа — новая группа, даже если ключ уже встречался:
    #    source_row_ids каждой группы остаётся непрерывным отрезком,
    #    поэтому ORD-001 проходит по построению (замечание №1).
    groups: dict[tuple, list[SpecItem]] = {}
    segment_counts: dict[tuple, int] = defaultdict(int)
    current_base: tuple | None = None
    current_key: tuple | None = None

    for item in items:
        base = _group_key(item)
        if current_base is not None and base == current_base:
            groups[current_key].append(item)
            continue

        segment = segment_counts[base]
        segment_counts[base] += 1
        current_base = base
        current_key = base + (segment,)
        groups[current_key] = [item]

    logger.info("Сгруппировано в {} групп", len(groups))

    # 1b. Поглощение фасонных изделий в трубы
    groups = _absorb_fittings(groups)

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
            group_items_list[0].type_mark,
            group_items_list[0].material,
            group_items_list[0].diameter,
        )
        work_items.append(work_item)

    # 4. Сортировка по min row_id (сохранение порядка СО)
    work_items.sort(key=lambda wi: min(wi.source_row_ids))

    logger.info("Группировка завершена: {} WorkItem", len(work_items))

    return work_items


_KIT_WC_PATTERNS = (
    "унитаз",
    "инсталляц",
    "кнопк",
    "сидень",
    "бачок",
)
_KIT_SINK_PATTERNS = (
    "раковин",
    "смесител",
    "сифон",
    "донный клапан",
    "поддон",
    "душ",
)


def _sanitary_kit(item: SpecItem) -> str:
    """Определить тип комплекта санприбора (wc/sink/other).

    Args:
        item: Позиция СО.

    Returns:
        "wc" | "sink" | "other".
    """
    text = f"{item.type_mark} {item.name}".lower()
    if any(pattern in text for pattern in _KIT_WC_PATTERNS):
        return "wc"
    if any(pattern in text for pattern in _KIT_SINK_PATTERNS):
        return "sink"
    return "other"


def _norm_unit(unit: str | None) -> str:
    """Нормализовать единицу измерения для группировки.

    Args:
        unit: Исходная единица.

    Returns:
        "м.п." | "м²" | исходная строка.
    """
    raw = (unit or "").replace(" ", "").replace(".", "").lower()
    if raw in ("м", "мп"):
        return "м.п."
    if raw in ("м2", "м²"):
        return "м²"
    return (unit or "").strip()


def _norm_material(material: str | None) -> str:
    """Нормализовать материал (None и "" — одно и то же)."""
    return (material or "").strip().lower()


def _variant(item: SpecItem) -> str:
    """Вариант исполнения: имя + марка, если она не ГОСТ.

    PN/напряжение/модель обычно находятся в name, поэтому name входит
    в ключ; type_mark «ГОСТ …» — шум и не различает изделие.
    """
    name = (item.name or "").strip().lower()
    type_mark = (item.type_mark or "").strip().lower()
    if type_mark.startswith("гост") or not any(
        ch.isascii() and ch.isalnum() for ch in type_mark
    ):
        type_mark = ""
    return f"{name}|{type_mark}" if type_mark else name


def _group_key(item: SpecItem) -> tuple:
    """Сформировать ключ группировки.

    Args:
        item: SpecItem.

    Returns:
        Кортеж (block, section, variant, material, diameter, unit, tail).
    """
    if (item.block or "") == "Трубопроводы":
        return (
            item.block or "",
            item.section,
            "",
            _norm_material(item.material),
            item.diameter,
            _norm_unit(item.unit),
            "",
        )

    if (item.block or "") == "Арматура и КИП":
        return (
            item.block or "",
            item.section,
            _variant(item),
            "",
            item.diameter,
            _norm_unit(item.unit),
            "",
        )

    if (item.block or "") == "Санитарные приборы":
        room = (item.room or item.section or "").strip()
        return (
            item.block or "",
            room,
            "",
            "",
            None,
            "компл.",
            f"{_sanitary_kit(item)}|{room.lower()}",
        )

    return (
        item.block or "",
        item.section,
        item.type_mark.lower(),
        item.material,
        item.diameter,
        item.unit,
        (item.name or "").strip().lower(),
    )


_FITTING_PATTERNS = (
    "отвод",
    "тройник",
    "переход",
    "переходник",
    "муфта",
    "колено",
    "заглушка",
    "соединение",
    "угольник",
    "крестовина",
    "ниппель",
    "фланцевый переход",
    "монтажный комплект",
    "направляющая",
    "водорозетка",
    "соединитель-хомут",
    "резиновый соединитель",
    "редуктор нпвх",
    "ревизия",
)

# Противопожарные муфты и компенсаторы — отдельные позиции арматуры
# (эталон: стр. 467, 618, 621, 994, 1054), не поглощаются трубами.
_FITTING_EXCLUDES = ("противопожарн", "компенсатор")


def _is_fitting_group(group_list: list[SpecItem]) -> bool:
    """Проверить, что группа — фасонное изделие (по name).

    Args:
        group_list: Список SpecItem одной группы.

    Returns:
        True, если наименование содержит признак фасонного изделия.
    """
    if not group_list:
        return False
    name = (group_list[0].name or "").lower()
    return any(pattern in name for pattern in _FITTING_PATTERNS)


def _absorb_fittings(
    groups: dict[tuple, list[SpecItem]],
) -> dict[tuple, list[SpecItem]]:
    """Поглотить фасонные изделия в трубы (по section).

    Фасонные изделия не выводятся отдельными позициями ВОР: они
    входят в монтаж трубопровода («с фасонными изделиями
    и креплениями»). Группа фитинга удаляется, если в той же
    системе (section) есть хотя бы одна настоящая труба.

    Привязка по section, а не по diameter/material: у пресс-фитингов
    размер (d18, d22, d28…) не является DN, а материал труб
    и фитингов не совпадает.

    Args:
        groups: Словарь группировки {key: [SpecItem]}.

    Returns:
        Словарь без поглощённых групп фасонных изделий.
    """
    sections_with_pipes = {
        key[1]
        for key, group_list in groups.items()
        if key[0] == "Трубопроводы" and not _is_fitting_group(group_list)
    }

    absorbed = 0
    for key in list(groups.keys()):
        group_list = groups[key]
        name = (group_list[0].name or "").lower() if group_list else ""
        if any(word in name for word in _FITTING_EXCLUDES):
            continue
        if (
            key[0] == "Трубопроводы"
            and key[1] in sections_with_pipes
            and _is_fitting_group(group_list)
        ):
            del groups[key]
            absorbed += 1

    if absorbed:
        logger.info("Поглощение фасонных изделий: {} групп", absorbed)

    return groups


def _absorb_insulation(
    groups: dict[tuple, list[SpecItem]],
) -> tuple[dict[tuple, list[SpecItem]], set[tuple]]:
    """Поглотить изоляцию в трубы (замечание №3).

    Привязка по диаметру (key[4]): изоляция ⌀50 поглощается трубами
    ⌀50 — в любой системе, независимо от материала (у изоляции это
    материал изоляции, у трубы — материал трубы, они не совпадают).

    - Все трубы найденного диаметра получают has_insulation=True.
    - Все группы изоляции этого диаметра удаляются из groups.
    - Если для диаметра нет труб — изоляция остаётся отдельной
      строкой (has_insulation=False).
    - Окожушка (`_is_duct_cover`) не поглощается никогда.

    Args:
        groups: Словарь группировки {key: [SpecItem]}.

    Returns:
        Кортеж (обновлённый словарь групп, набор ключей труб с изоляцией).
    """
    insulation_by_diameter: dict[int, list[tuple]] = defaultdict(list)
    pipes_by_diameter: dict[int, list[tuple]] = defaultdict(list)
    keep_keys: set[tuple] = set()

    for key, group_list in groups.items():
        block = key[0]
        diameter = key[4]

        if block == "Покрытие":
            # Окожушка — отдельный блок (м²), не поглощается в трубы.
            continue

        if diameter is None:
            continue

        if block == "Тепловая изоляция трубопроводов" and _is_duct_cover(group_list):
            # Окожушка — отдельная строка, флаг трубам не ставим.
            continue

        if (
            block == "Тепловая изоляция трубопроводов"
            and _norm_unit(group_list[0].unit) == "м.п."
        ):
            # Изоляция труб (цилиндры, м.п.) остаётся отдельной строкой:
            # объём не теряем, но трубам ставим флаг «с изоляцией».
            keep_keys.add(key)
            insulation_by_diameter[diameter].append(key)
            continue

        if block == "Тепловая изоляция трубопроводов":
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
            if ins_key in keep_keys:
                continue
            del groups[ins_key]

        logger.info(
            "Поглощение изоляции: DN{}: труб={}, изоляций={}",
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
) -> WorkItem:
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

    Returns:
        Сформированный WorkItem.
    """
    if not block:
        logger.warning(
            "Позиция без блока: row_id={}, name={}",
            items[0].row_id,
            items[0].name,
        )
        block = "Прочее"

    source_row_ids = [item.row_id for item in items]
    quantity = sum(item.quantity for item in items)

    # 7% только для труб и воздуховодов
    if block in _QUANTITY_COEFF_BLOCKS:
        quantity *= QUANTITY_COEFF

    if block == "Санитарные приборы":
        # Количество суммируем по позициям; комплект формируется выше.
        unit = "компл."
    elif block == "Тепловая изоляция трубопроводов":
        # Изоляция трубопроводов учитывается в м.п.
        if unit.replace(".", "").strip().lower() in ("м", "мп"):
            unit = "м.п."
    elif block == "Покрытие" and unit.replace(" ", "").lower() in ("м2", "м²"):
        # Окожушка/защитное покрытие — м².
        unit = "м²"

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
        insulation_length=quantity if has_insulation else None,
        type_mark=items[0].type_mark or type_mark,
        name=items[0].name or "",
        material=material,
        diameter=diameter,
        room=items[0].room,
    )


def _determine_work_type(block: str) -> WorkType:
    """Определить тип работ по блоку.

    Args:
        block: Каноническое название блока.

    Returns:
        WorkType.
    """
    return _BLOCK_TO_WORK_TYPE.get(block, WorkType.MONTAGE)
