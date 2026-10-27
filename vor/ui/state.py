"""Обёртка над app.storage.user для долгоживущего состояния UI.

Сохраняет и восстанавливает:
- Выбранная спецификация (selected_spec).
- Выбранная ВОР (selected_vor).
- Тип генератора (generator_type).
- Путь к выходному xlsx (output_path).
- Позиции ВОР после генерации (work_items, JSON list[dict]).

Fallback: при недоступности app.storage.user (вне NiceGUI-контекста)
значения хранятся в модульном dict _fallback.

Приведение типов:
- selected_spec / selected_vor: int (публичный API) ↔ str (storage).
- generator_type: str как есть.
- work_items: list[WorkItem] (публичный API) → list[dict] (JSON).

Этап: 2.6
"""

from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Any

from nicegui import app

from vor.models import WorkItem

# ============================================
# КОНСТАНТЫ-КЛЮЧИ
# ============================================

KEY_SELECTED_SPEC = "selected_spec"
KEY_SELECTED_VOR = "selected_vor"
KEY_GENERATOR_TYPE = "generator_type"
KEY_OUTPUT_PATH = "output_path"
KEY_WORK_ITEMS = "work_items"
KEY_LAST_SPEC_ID = "last_spec_id"
KEY_LAST_VOR_ID = "last_vor_id"

# ============================================
# FALLBACK STORAGE
# ============================================

# Module-level fallback — РЕАЛЬНО хранит значения.
# Используется, когда app.storage.user недоступен
# (вне NiceGUI-контекста) или инициализирован.
_fallback: dict[str, Any] = {
    KEY_GENERATOR_TYPE: "template",
}

# ============================================
# ВНУТРЕННИЕ ФУНКЦИИ
# ============================================


def _get(key: str, default: Any = None) -> Any:
    """Прочитать значение из storage или fallback.

    Args:
        key: Ключ хранилища.
        default: Значение по умолчанию.

    Returns:
        Значение из app.storage.user или _fallback.
    """
    try:
        return app.storage.user.get(key, default)
    except (RuntimeError, AttributeError):
        return _fallback.get(key, default)


def _set(key: str, value: Any) -> None:
    """Записать значение в storage или fallback.

    Args:
        key: Ключ хранилища.
        value: Значение для сохранения.
    """
    try:
        app.storage.user[key] = value
    except (RuntimeError, AttributeError):
        _fallback[key] = value


# ============================================
# ФЛАГ RESTORE (для подавления on_change)
# ============================================

_restoring: dict[str, bool] = {}


def is_restoring() -> bool:
    """Проверить, находится ли код в фазе restore.

    Returns:
        True, если set_value вызван из restore-логики.
    """
    return bool(_restoring.get("active"))


def safe_set(select: Any, value: Any) -> None:
    """Установить значение UI-элемента, подавляя on_change.

    Args:
        select: UI-элемент (ui.select).
        value: Значение для установки.
    """
    _restoring["active"] = True
    try:
        select.set_value(value)
        select.update()
    finally:
        _restoring["active"] = False


# ============================================
# ПУБЛИЧНЫЙ API
# ============================================


def get_selected_spec() -> int | None:
    """Восстановить ID выбранной спецификации.

    Returns:
        ID спецификации или None, если не сохранено.
    """
    value = _get(KEY_SELECTED_SPEC)
    if value is None:
        return None
    return int(value)


def save_selected_spec(spec_id: int | None) -> None:
    """Сохранить ID выбранной спецификации.

    Args:
        spec_id: ID спецификации или None.
    """
    _set(KEY_SELECTED_SPEC, str(spec_id) if spec_id is not None else None)


def get_selected_vor() -> int | None:
    """Восстановить ID выбранной ВОР.

    Returns:
        ID ВОР или None, если не сохранено.
    """
    value = _get(KEY_SELECTED_VOR)
    if value is None:
        return None
    return int(value)


def save_selected_vor(vor_id: int | None) -> None:
    """Сохранить ID выбранной ВОР.

    Args:
        vor_id: ID ВОР или None.
    """
    _set(KEY_SELECTED_VOR, str(vor_id) if vor_id is not None else None)


def get_generator_type() -> str:
    """Восстановить тип генератора.

    "hybrid" нормализуется в "template": HybridGenerator не реализован
    (этап 6), и старое значение в storage иначе блокирует валидацию.

    Returns:
        Тип генератора ("template"). По умолчанию "template".
    """
    value = str(_get(KEY_GENERATOR_TYPE, "template"))
    if value == "hybrid":
        return "template"
    return value


def save_generator_type(generator_type: str) -> None:
    """Сохранить тип генератора.

    Args:
        generator_type: Тип генератора ("template" | "hybrid").
    """
    _set(KEY_GENERATOR_TYPE, generator_type)


def get_output_path() -> str | None:
    """Восстановить путь к сгенерированному xlsx.

    Returns:
        Путь в виде строки или None, если генерации ещё не было.
    """
    value = _get(KEY_OUTPUT_PATH)
    return str(value) if value else None


def save_output_path(path: str | Path | None) -> None:
    """Сохранить путь к сгенерированному xlsx.

    Args:
        path: Путь к файлу или None (сбросить).
    """
    _set(KEY_OUTPUT_PATH, str(path) if path is not None else None)


def get_work_items() -> list[dict] | None:
    """Восстановить позиции ВОР после генерации.

    Returns:
        Список словарей (JSON) или None, если генерации не было.
    """
    value = _get(KEY_WORK_ITEMS)
    return list(value) if value else None


def save_work_items(items: list[WorkItem] | None) -> None:
    """Сохранить позиции ВОР после генерации.

    Сохраняется list[dict] в JSON-режиме (StrEnum → str),
    чтобы значение было сериализуемо в app.storage.user.

    Args:
        items: Список WorkItem или None (сбросить).
    """
    if items:
        _set(KEY_WORK_ITEMS, [item.model_dump(mode="json") for item in items])
    else:
        _set(KEY_WORK_ITEMS, None)


def get_last_spec_id() -> int | None:
    """Восстановить ID СО, для которой сгенерирован ВОР.

    Returns:
        ID спецификации или None.
    """
    value = _get(KEY_LAST_SPEC_ID)
    if value is None:
        return None
    return int(value)


def save_last_spec_id(spec_id: int | None) -> None:
    """Сохранить ID СО последней генерации.

    Args:
        spec_id: ID спецификации или None (сбросить).
    """
    _set(KEY_LAST_SPEC_ID, str(spec_id) if spec_id is not None else None)


def get_last_vor_id() -> int | None:
    """Восстановить ID ВОР последней генерации.

    Returns:
        ID ВОР или None.
    """
    value = _get(KEY_LAST_VOR_ID)
    if value is None:
        return None
    return int(value)


def save_last_vor_id(vor_id: int | None) -> None:
    """Сохранить ID ВОР последней генерации.

    Args:
        vor_id: ID ВОР или None (сбросить).
    """
    _set(KEY_LAST_VOR_ID, str(vor_id) if vor_id is not None else None)


def clear() -> None:
    """Очистить всё состояние (storage + fallback)."""
    with contextlib.suppress(RuntimeError, AttributeError):
        app.storage.user.clear()
    _fallback.clear()
    _fallback[KEY_GENERATOR_TYPE] = "template"
