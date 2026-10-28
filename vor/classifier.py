"""Классификатор позиций спецификации.

Определяет для каждой позиции SpecItem:
- block: каноническое название блока из blocks/<discipline>.yaml.

Поток:
    spec_parser → normalizer → classifier → grouper → ...

Пример:
    from vor.classifier import classify_items

    items = classify_items(normalized_items, "ВК")
"""

from loguru import logger

from vor.exceptions import ClassificationError
from vor.models import SpecItem
from vor.references.loader import load_blocks


def classify_items(items: list[SpecItem], discipline: str) -> list[SpecItem]:
    """Классифицировать позиции: определить блок.

    Проверяет type_mark и name каждой позиции против patterns
    из blocks/<discipline>.yaml. Первый совпавший блок по порядку
    YAML (от общего к специфичному) становится результатом.

    Args:
        items: Список нормализованных SpecItem.
        discipline: Код дисциплины (напр. "ВК").

    Returns:
        Обновлённый список SpecItem с заполненным block (str | None).

    Raises:
        ClassificationError: Если файл blocks/<discipline>.yaml не найден.
    """
    if not items:
        logger.info("classify_items: пустой список, пропуск")
        return []

    blocks = _load_block_patterns(discipline)
    logger.info("Классификация: {} позиций, {} блоков", len(items), len(blocks))

    classified_count = 0
    unclassified_count = 0

    for item in items:
        block = _match_block(item, blocks)
        item.block = block

        if block is not None:
            classified_count += 1
        else:
            unclassified_count += 1
            logger.warning(
                "Классификация: позиция row={} не классифицирована "
                "(type_mark={}, name={})",
                item.row_id,
                item.type_mark,
                item.name,
            )

    logger.info(
        "Классификация завершена: {} классифицировано, {} не классифицировано",
        classified_count,
        unclassified_count,
    )

    return items


def _load_block_patterns(discipline: str) -> dict[str, dict]:
    """Загрузить блоки дисциплины.

    Args:
        discipline: Код дисциплины (напр. "ВК").

    Returns:
        Словарь {key: {canonical, patterns}}.

    Raises:
        ClassificationError: Если файл blocks/<discipline>.yaml не найден.
    """
    try:
        return load_blocks(discipline)
    except FileNotFoundError as err:
        raise ClassificationError(
            f"Файл блоков не найден: blocks/{discipline}.yaml. "
            "Это ошибка конфигурации — создайте справочник блоков."
        ) from err


_PIPE_OVERRIDE_PATTERNS = (
    # Трубы (эталон: стр. 116-119, 1154-1156, 1279)
    "труба белая",
    "труба полипропиленовая",
    # Фитинги/крепёж из «Соединительных деталей» (в эталоне отдельных
    # строк нет — поглощаются монтажом труб).
    "направляющая",
    "водорозетка",
    "соединитель-хомут",
    "резиновый соединитель",
    "редуктор нпвх",
    "ревизия",
)


_EQUIPMENT_OVERRIDE_PATTERNS = (
    # ГМ-40, ГМ-50 (эталон стр. 910 — «Оборудование»)
    "головка соединительная",
    # пожарный рукав; в эталоне нет — логично «Оборудование»
    "напорный рукав",
    # ГР-40; в эталоне нет — логично «Оборудование»
    "рукавная напорная головка",
    "рукавная головка",
)


def _is_fitting_text(text: str) -> bool:
    """Проверить, что текст — фасонное изделие (не арматура).

    Противопожарные муфты и компенсаторы (в т.ч. «гибкая вставка»)
    остаются в арматуре — как в эталоне.

    Args:
        text: Нижний регистр «type_mark name».

    Returns:
        True, если позиция — фасонное изделие.
    """
    if any(
        word in text for word in ("противопожарн", "компенсатор", "воздухоотводчик")
    ):
        return False
    patterns = (
        "отвод ",
        "тройник",
        "переход",
        "переходник",
        "муфта",
        "колено",
        "вставка",
        "заглушка",
        "соединение",
        "угольник",
        "крестовина",
        "ниппель",
        "фланцевый переход",
        "монтажный комплект",
    )
    return any(pattern in text for pattern in patterns)


def _match_block(item: SpecItem, blocks: dict) -> str | None:
    """Найти блок по patterns.

    Простой цикл: первый совпавший по порядку YAML.
    Порядок YAML от общего к специфичному.

    Args:
        item: Нормализованная позиция.
        blocks: Словарь блоков из load_blocks().

    Returns:
        Canonical name блока или None.
    """
    text = f"{item.type_mark} {item.name}".lower()

    # Окожушка/защитное покрытие — отдельный блок «Покрытие»,
    # приоритет выше категории раздела СО («Тепловая изоляция»).
    # «оцинкованн» учитываем только в контексте изоляции/покрытия/листа,
    # иначе бочки/оборудование с оцинкованным хомутом уходят в «Покрытие».
    is_cover = (
        "окожух" in text
        or "кожух" in text
        or (
            "оцинкованн" in text
            and any(word in text for word in ("изоляц", "покрыт", "лист"))
        )
    )
    if is_cover:
        return "Покрытие"

    if any(pattern in text for pattern in _PIPE_OVERRIDE_PATTERNS):
        # «Ревизия» — только из арматуры/соединительных деталей.
        if "ревизия" in text and item.category not in (
            "Арматура и КИП",
            "Соединительные детали трубопроводов",
        ):
            pass
        else:
            return "Трубопроводы"

    # Пожарные рукава/головки — «Оборудование», хотя в СО лежат
    # в «Соединительных деталях» (category = «Арматура»).
    if any(pattern in text for pattern in _EQUIPMENT_OVERRIDE_PATTERNS):
        return "Оборудование"

    if item.category:
        canonicals = {info["canonical"] for info in blocks.values()}
        if item.category in canonicals:
            # Фасонные изделия из раздела «Трубопроводная арматура»
            # уходят в «Трубопроводы», чтобы grouper поглотил их
            # в монтаж труб (эталон: отдельных строк нет).
            if item.category == "Арматура и КИП" and (_is_fitting_text(text)):
                return "Трубопроводы"

            logger.debug(
                "Блок по категории СО: row={} → '{}'",
                item.row_id,
                item.category,
            )
            return item.category

    for _key, info in blocks.items():
        for pattern in info["patterns"]:
            if pattern.lower() in text:
                logger.debug(
                    "Совпадение: row={} → блок '{}' (pattern='{}')",
                    item.row_id,
                    info["canonical"],
                    pattern,
                )
                return info["canonical"]

    return None
