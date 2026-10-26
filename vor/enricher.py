"""Обогатитель позиций ВОР.

Добавляет в список WorkItem строки ПНР и участия в комплексном
опробовании для каждой системы.

Поток:
    name_generator -> enricher -> validator (после 1.16)

Пример:
    from vor.enricher import enrich_items

    enriched = enrich_items(work_items, "ВК")
"""

from collections import defaultdict

from loguru import logger

from vor.models import WorkItem, WorkType


def enrich_items(items: list[WorkItem], _discipline: str) -> list[WorkItem]:
    """Обогатить список WorkItem: добавить ПНР и участие в комплексном.

    Для каждой уникальной системы создаёт две строки:
    1. ПНР на индивидуальные испытания (work_type=PNR).
    2. Участие в комплексном опробовании (work_type=COMPLEX_TEST).

    Вставляет их после всех WorkItem своей системы, сохраняя
    порядок оригинальных позиций.

    Если система уже имеет ПНР или участие — дубликат не создаётся.

    Args:
        items: Список WorkItem (из grouper + name_generator).
        discipline: Код дисциплины (для логирования).

    Returns:
        Расширенный список WorkItem.
    """
    if not items:
        logger.info("enrich_items: пустой список, пропуск")
        return []

    systems_data, systems_with_pnr, systems_with_complex = _collect_systems(items)

    if not systems_data:
        logger.info("enrich_items: нет систем для обогащения")
        return list(items)

    pnr_items: list[WorkItem] = []
    complex_items: list[WorkItem] = []

    for system, system_items in systems_data.items():
        if system not in systems_with_pnr:
            pnr_items.append(_create_pnr_item(system, system_items))
        if system not in systems_with_complex:
            complex_items.append(
                _create_complex_participation_item(system, system_items)
            )

    enriched = _interleave_after_system(items, pnr_items, complex_items)

    logger.info(
        "Обогащение: +{} ПНР, +{} участие, всего {} WorkItem",
        len(pnr_items),
        len(complex_items),
        len(enriched),
    )

    return enriched


def _collect_systems(
    items: list[WorkItem],
) -> tuple[dict[str, list[WorkItem]], set[str], set[str]]:
    """Сгруппировать WorkItem по system.

    Собирает все обычные WorkItem для каждой уникальной системы,
    исключая уже существующие ПНР и участие.
    Также возвращает множества систем, где уже есть ПНР и участие.

    Args:
        items: Список WorkItem.

    Returns:
        Кортеж (словарь {system: [WorkItem]}, системы с ПНР,
        системы с участием).
    """
    systems: dict[str, list[WorkItem]] = defaultdict(list)
    systems_with_pnr: set[str] = set()
    systems_with_complex: set[str] = set()

    for item in items:
        system = item.system
        if not system:
            continue

        if item.is_pnr:
            systems_with_pnr.add(system)
            continue
        if item.is_complex:
            systems_with_complex.add(system)
            continue

        systems[system].append(item)

    return dict(systems), systems_with_pnr, systems_with_complex


def _create_pnr_item(system: str, system_items: list[WorkItem]) -> WorkItem:
    """Создать WorkItem ПНР на индивидуальные испытания.

    Args:
        system: Название системы (напр. "В1.2").
        system_items: Все WorkItem этой системы.

    Returns:
        Сформированный WorkItem ПНР.
    """
    source_row_ids: list[int] = []
    for item in system_items:
        source_row_ids.extend(item.source_row_ids)

    discipline = system_items[0].discipline

    return WorkItem(
        source_row_ids=source_row_ids,
        discipline=discipline,
        block="Пусконаладочные работы",
        system=system,
        work_name=f'ПНР на индивидуальные испытания системы "{system}"',
        unit="компл.",
        quantity=1,
        work_type=WorkType.PNR,
        is_pnr=True,
        is_complex=False,
        has_insulation=False,
        type_mark=None,
        material=None,
        diameter=None,
    )


def _create_complex_participation_item(
    system: str, system_items: list[WorkItem]
) -> WorkItem:
    """Создать WorkItem участия в комплексном опробовании.

    Args:
        system: Название системы (напр. "В1.2").
        system_items: Все WorkItem этой системы.

    Returns:
        Сформированный WorkItem участия.
    """
    source_row_ids: list[int] = []
    for item in system_items:
        source_row_ids.extend(item.source_row_ids)

    discipline = system_items[0].discipline

    return WorkItem(
        source_row_ids=source_row_ids,
        discipline=discipline,
        block="Комплексное опробование",
        system=system,
        work_name=f'Участие в комплексном (совместном) опробовании системы "{system}"',
        unit="компл.",
        quantity=1,
        work_type=WorkType.COMPLEX_TEST,
        is_pnr=False,
        is_complex=True,
        has_insulation=False,
        type_mark=None,
        material=None,
        diameter=None,
    )


def _interleave_after_system(
    items: list[WorkItem],
    pnr_items: list[WorkItem],
    complex_items: list[WorkItem],
) -> list[WorkItem]:
    """Вставить ПНР и участие после последней WorkItem каждой системы.

    Использует словари по system — устраняет рассинхрон порядка
    (П9-2): pnr_items/complex_items строятся в порядке первого
    появления системы, а вставляются в порядке последнего.

    Args:
        items: Оригинальный список WorkItem.
        pnr_items: Список WorkItem ПНР.
        complex_items: Список WorkItem участия.

    Returns:
        Расширенный список WorkItem.
    """
    result: list[WorkItem] = []

    pnr_by_system: dict[str, WorkItem] = {it.system: it for it in pnr_items}
    complex_by_system: dict[str, WorkItem] = {it.system: it for it in complex_items}

    # Индексы последних WorkItem каждой системы
    last_index_by_system: dict[str, int] = {}
    for i, item in enumerate(items):
        if not item.system or item.is_pnr or item.is_complex:
            continue
        last_index_by_system[item.system] = i

    # Строим результат
    for i, item in enumerate(items):
        result.append(item)

        # Если это последняя WorkItem системы — вставляем ПНР+участие
        if i == last_index_by_system.get(item.system):
            if item.system in pnr_by_system:
                result.append(pnr_by_system[item.system])
            if item.system in complex_by_system:
                result.append(complex_by_system[item.system])

    return result
