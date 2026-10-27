"""Валидатор позиций ВОР.

Проверяет список WorkItem по правилам, загруженным из
vor/references/validators/<discipline>.yaml.

Поток:
    name_generator -> validator -> enricher

Пример:
    from vor.validator import validate

    errors = validate(work_items, discipline="ВК")
"""

from collections.abc import Callable
from typing import Any

from loguru import logger

from vor.models import ValidationError, WorkItem
from vor.references.loader import load_validators

# ============================================
# ТИПЫ
# ============================================

CheckFunc = Callable[[WorkItem, dict[str, Any]], list[ValidationError]]
CheckFuncList = Callable[[list[WorkItem], dict[str, Any]], list[ValidationError]]

# Placeholder для rule_id в check-функциях (заменяется в validate())
_CHECK_RULE_ID = "CHECK"


# ============================================
# CHECK-ФУНКЦИИ
# ============================================


def _must_contain_any(
    work_item: WorkItem, params: dict[str, Any]
) -> list[ValidationError]:
    """Проверить, что work_name содержит хотя бы одно из слов.

    Args:
        work_item: Позиция ВОР.
        params: Словарь с ключом "words" (list[str]).

    Returns:
        Список ошибок (пустой — если хотя бы одно слово найдено).
    """
    words: list[str] = params.get("words", [])
    if not words:
        return []

    work_name_lower = work_item.work_name.lower()

    for word in words:
        if word.lower() in work_name_lower:
            return []

    return [
        ValidationError(
            rule_id=_CHECK_RULE_ID,
            severity="critical",
            message="Наименование должно содержать «Монтаж» или «Установка»",
            work_name=work_item.work_name,
            source_row_ids=work_item.source_row_ids,
        )
    ]


def _block_not_empty(
    work_item: WorkItem, _params: dict[str, Any]
) -> list[ValidationError]:
    """Проверить, что блок не пустой.

    Args:
        work_item: Позиция ВОР.
        params: Не используется.

    Returns:
        Список ошибок (пустой — если блок заполнен).
    """
    if not work_item.block or not work_item.block.strip():
        return [
            ValidationError(
                rule_id=_CHECK_RULE_ID,
                severity="critical",
                message="Блок не может быть пустым",
                work_name=work_item.work_name,
                source_row_ids=work_item.source_row_ids,
            )
        ]
    return []


def _material_present(
    work_item: WorkItem, params: dict[str, Any]
) -> list[ValidationError]:
    """Проверить, что материал указан.

    Проверка имеет смысл только для блоков, перечисленных в params
    ("blocks"): трубы. Для изоляции материала нет (в наименовании
    используется insulation_type), для арматуры, оборудования,
    водомерных узлов и санитарных приборов материал не требуется.

    Args:
        work_item: Позиция ВОР.
        params: Словарь с необязательным ключом "blocks" (list[str]).

    Returns:
        Список ошибок (пустой — если материал есть или блок не проверяется).
    """
    blocks: list[str] = params.get("blocks", [])
    if blocks and work_item.block not in blocks:
        return []

    if work_item.material is None:
        return [
            ValidationError(
                rule_id=_CHECK_RULE_ID,
                severity="warning",
                message="В наименовании не указан материал",
                work_name=work_item.work_name,
                source_row_ids=work_item.source_row_ids,
            )
        ]
    return []


def _diameter_present(
    work_item: WorkItem, params: dict[str, Any]
) -> list[ValidationError]:
    """Проверить, что диаметр указан.

    Проверка имеет смысл только для блоков, перечисленных в params
    ("blocks"), и единиц из params ("units"). Для рулонов/матов
    изоляции (м²) диаметра нет по природе, поэтому GEN-004
    ограничен длинномерными (м.п.).

    Args:
        work_item: Позиция ВОР.
        params: Необязательные ключи "blocks" (list[str])
            и "units" (list[str]).

    Returns:
        Список ошибок (пустой — если диаметр есть или позиция
        не проверяется).
    """
    blocks: list[str] = params.get("blocks", [])
    if blocks and work_item.block not in blocks:
        return []

    units: list[str] = params.get("units", [])
    if units and work_item.unit not in units:
        return []

    if work_item.diameter is None:
        return [
            ValidationError(
                rule_id=_CHECK_RULE_ID,
                severity="warning",
                message="В наименовании не указан диаметр",
                work_name=work_item.work_name,
                source_row_ids=work_item.source_row_ids,
            )
        ]
    return []


def _quantity_positive(
    work_item: WorkItem, _params: dict[str, Any]
) -> list[ValidationError]:
    """Проверить, что количество > 0.

    Args:
        work_item: Позиция ВОР.
        params: Не используется.

    Returns:
        Список ошибок (пустой — если количество положительное).
    """
    if work_item.quantity <= 0:
        return [
            ValidationError(
                rule_id=_CHECK_RULE_ID,
                severity="critical",
                message="Количество должно быть > 0",
                work_name=work_item.work_name,
                source_row_ids=work_item.source_row_ids,
            )
        ]
    return []


def _block_allowed(
    work_item: WorkItem, params: dict[str, Any]
) -> list[ValidationError]:
    """Проверить, что блок входит в список допустимых.

    Args:
        work_item: Позиция ВОР.
        params: Словарь с ключом "allowed_blocks" (list[str]).

    Returns:
        Список ошибок (пустой — если блок допустим).
    """
    allowed_blocks: list[str] = params.get("allowed_blocks", [])

    if allowed_blocks and work_item.block in allowed_blocks:
        return []

    return [
        ValidationError(
            rule_id=_CHECK_RULE_ID,
            severity="critical",
            message=f"Блок «{work_item.block}» не входит в допустимые: {allowed_blocks}",
            work_name=work_item.work_name,
            source_row_ids=work_item.source_row_ids,
        )
    ]


def _order_preserved(
    items: list[WorkItem], _params: dict[str, Any]
) -> list[ValidationError]:
    """Проверить, что порядок source_row_ids сохранён.

    Проверяет порядок только для обычных WorkItem
    (is_pnr=False и is_complex=False). ПНР и участие
    в комплексном опробовании пропускаются.

    Args:
        items: Полный список позиций ВОР.
        params: Не используется.

    Returns:
        Список ошибок для каждой пары с нарушенным порядком.
    """
    errors: list[ValidationError] = []

    if len(items) < 2:
        return errors

    # Фильтруем только обычные WorkItem (без ПНР и комплексного)
    regular_items: list[WorkItem] = [
        item for item in items if not item.is_pnr and not item.is_complex
    ]

    if len(regular_items) < 2:
        return errors

    for i in range(1, len(regular_items)):
        prev_max = max(regular_items[i - 1].source_row_ids)
        curr_min = min(regular_items[i].source_row_ids)

        if curr_min <= prev_max:
            errors.append(
                ValidationError(
                    rule_id=_CHECK_RULE_ID,
                    severity="critical",
                    message="Порядок позиций ВОР должен соответствовать СО",
                    work_name=regular_items[i].work_name,
                    source_row_ids=regular_items[i].source_row_ids,
                )
            )

    return errors


# ============================================
# РЕЕСТР CHECK-ФУНКЦИЙ
# ============================================

_CHECKS: dict[str, CheckFunc] = {
    "must_contain_any": _must_contain_any,
    "block_not_empty": _block_not_empty,
    "material_present": _material_present,
    "diameter_present": _diameter_present,
    "quantity_positive": _quantity_positive,
    "block_allowed": _block_allowed,
}

# Отдельный реестр для check-функций, принимающих весь список
_CHECKS_LIST: dict[str, CheckFuncList] = {
    "order_preserved": _order_preserved,
}


def _load_rules(discipline: str) -> list[dict[str, Any]]:
    """Загрузить правила валидации для дисциплины.

    Args:
        discipline: Код дисциплины (напр. "ВК").

    Returns:
        Список правил из YAML.
    """
    return load_validators(discipline)


# ============================================
# ОСНОВНАЯ ФУНКЦИЯ
# ============================================


def validate(items: list[WorkItem], discipline: str = "ВК") -> list[ValidationError]:
    """Проверить список WorkItem по правилам дисциплины.

    Проверяет ВСЕ WorkItem по ВСЕМ правилам. Не останавливается
    на первой ошибке — возвращает полный список всех замечаний.

    Args:
        items: Список позиций ВОР.
        discipline: Код дисциплины.

    Returns:
        Список ошибок валидации (пустой — всё ок).
    """
    rules = _load_rules(discipline)
    errors: list[ValidationError] = []

    for rule in rules:
        rule_id = rule.get("id", "")
        severity = rule.get("severity", "info")
        check_name = rule.get("check", "")
        params = rule.get("params", {})
        message = rule.get("message", "")

        check_fn = _CHECKS.get(check_name)
        check_list_fn = _CHECKS_LIST.get(check_name)

        if check_fn is None and check_list_fn is None:
            logger.error("Неизвестный check: {}", check_name)
            continue

        # Часть проверок работает со всем списком, а не с одним item
        if check_list_fn is not None:
            rule_errors = check_list_fn(items, params)
        else:
            rule_errors = []
            for item in items:
                rule_errors.extend(check_fn(item, params))

        # Проставляем rule_id, severity и message
        for err in rule_errors:
            err.rule_id = rule_id
            err.severity = severity
            err.message = message

        errors.extend(rule_errors)

    return errors
