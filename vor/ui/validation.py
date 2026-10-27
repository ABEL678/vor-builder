"""Вкладка «Валидация» для NiceGUI-приложения.

Выбирает СО из БД, вызывает pipeline.generate_vor(output_path=None, db_path=None),
показывает таблицу ошибок валидации.

Этап: 2.4
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from nicegui import ui

from vor.db import Database
from vor.pipeline import generate_vor
from vor.ui.state import (
    get_generator_type,
    get_selected_spec,
    is_restoring,
    safe_set,
    save_selected_spec,
)

# ============================================
# ОБРАБОТЧИК on_change
# ============================================


def _on_spec_change(e) -> None:
    """Сохранить selected_spec при изменении ui.select.

    Args:
        e: Событие изменения select.
    """
    if is_restoring():
        return
    if e.value is not None:
        save_selected_spec(int(e.value))


# ============================================
# КОЛОНКИ ТАБЛИЦЫ ОШИБОК ВАЛИДАЦИИ
# ============================================

SEVERITY_LABELS: dict[str, str] = {
    "critical": "Критично",
    "warning": "Предупреждение",
    "info": "Инфо",
}

VALIDATION_COLUMNS: list[dict[str, Any]] = [
    {"name": "row", "label": "Строка", "field": "row"},
    {"name": "rule_id", "label": "Правило", "field": "rule_id", "sortable": True},
    {"name": "severity", "label": "Важность", "field": "severity", "sortable": True},
    {"name": "message", "label": "Сообщение", "field": "message"},
]


# ============================================
# МОДУЛЬНЫЕ ПЕРЕМЕННЫЕ (для доступа из async-функций)
# ============================================

_error_table: ui.table | None = None
_status_label: ui.label | None = None


# ============================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================


def _specs_to_select_options(specs: list[dict[str, Any]]) -> dict[str, str]:
    """Преобразовать спецификации в опции для ui.select.

    Args:
        specs: Список спецификаций из db.list_specifications().

    Returns:
        Словарь {spec_id: "spec_code (revision, discipline)"}.
    """
    options: dict[str, str] = {}
    for spec in specs:
        label = f"{spec['spec_code']} ({spec['revision']}, {spec['discipline']})"
        options[str(spec["id"])] = label
    return options


def _severity_value(severity: Any) -> str:
    """Вернуть строковое значение severity (enum или str).

    validator.py присваивает err.severity строку напрямую
    (validate_assignment выключен), поэтому .value есть не всегда.

    Args:
        severity: Severity или str.

    Returns:
        "critical" | "warning" | "info".
    """
    return str(getattr(severity, "value", severity))


def _severity_label(severity: Any) -> str:
    """Русская подпись важности.

    Args:
        severity: Severity или str.

    Returns:
        «Критично» / «Предупреждение» / «Инфо».
    """
    value = _severity_value(severity)
    return SEVERITY_LABELS.get(value, value)


def _validation_errors_to_rows(errors: list) -> list[dict[str, Any]]:
    """Преобразовать ValidationError в строки таблицы.

    Args:
        errors: Список ValidationError из pipeline.

    Returns:
        Список словарей для ui.table.
    """
    rows: list[dict[str, Any]] = []
    for err in errors:
        row_ids = (
            ", ".join(str(r) for r in err.source_row_ids) if err.source_row_ids else "—"
        )
        rows.append(
            {
                "row": row_ids,
                "rule_id": err.rule_id,
                "severity": _severity_label(err.severity),
                "message": err.message,
            }
        )
    return rows


# ============================================
# ПУБЛИЧНЫЙ ИНТЕРФЕЙС
# ============================================


def create_validation_tab() -> None:
    """Создать элементы вкладки «Валидация».

    Создаёт заголовок, выбор спецификации, кнопку «Проверить»,
    статус, таблицу ошибок валидации внутри текущего ui.tab_panel.

    Восстанавливает selected_spec из state.
    По кнопке «Проверить» вызывает pipeline.generate_vor() в фоне
    и отображает ошибки валидации в таблице.
    """
    global _error_table, _status_label

    # Заголовок
    ui.label("Валидация СО").classes("text-h5 mt-4")
    ui.label("Выберите СО → Проверить. Результат — таблица ошибок.").classes(
        "text-caption"
    )

    # Выбор спецификации
    ui.label("Спецификация")
    spec_select = ui.select(options={}).classes("w-1/2")

    # Обработчик события
    spec_select.on_value_change(_on_spec_change)

    # Кнопка «Проверить»
    async def on_check_click() -> None:
        await _check_validation(spec_select.value)

    ui.button("Проверить", on_click=on_check_click)

    # Статус
    _status_label = ui.label()

    # Таблица ошибок валидации
    _error_table = ui.table(columns=VALIDATION_COLUMNS, rows=[]).props(
        'no-data-label="Нет данных"'
    )

    # Загрузить опции при инициализации
    _refresh_spec_select(spec_select)


def _refresh_spec_select(select: ui.select) -> None:
    """Обновить опции выбора спецификации из БД.

    Восстанавливает selected_spec из state после загрузки опций.

    Args:
        select: Элемент ui.select для обновления.
    """
    with Database() as db:
        specs = db.list_specifications()

    options = _specs_to_select_options(specs)
    select.options = options
    select.update()

    # Восстановить selected_spec из state
    saved_spec = get_selected_spec()
    if saved_spec is not None and str(saved_spec) in select.options:
        safe_set(select, str(saved_spec))


async def _check_validation(spec_id: int | None) -> None:
    """Вызвать pipeline.generate_vor и показать ошибки валидации.

    Запускает полный пайплайн генерации ВОР (output_path=None, db_path=None)
    в фоне через asyncio.to_thread, извлекает validation_errors
    и отображает в таблице.

    Args:
        spec_id: ID выбранной спецификации.
    """
    global _error_table, _status_label

    if spec_id is None:
        ui.notify("Выберите спецификацию", type="warning")
        return

    generator_type = get_generator_type()

    with Database() as db:
        spec = db.get_specification(spec_id)

    if spec is None:
        ui.notify(f"Спецификация ID={spec_id} не найдена", type="negative")
        return

    if not spec.get("source_file"):
        ui.notify("СО не имеет source_file (этап 3)", type="warning")
        return

    # Очистить результаты предыдущего прогона
    if _error_table is not None:
        _error_table.rows = []
        _error_table.update()

    # Уведомление «Проверка...» вместо карточки (не накапливается)
    ui.notify("Проверка...", type="info", spinner=True)

    try:
        result = await asyncio.to_thread(
            generate_vor,
            spec_path=spec["source_file"],
            discipline=spec["discipline"],
            spec_code=spec["spec_code"],
            revision=spec["revision"],
            generator_type=generator_type,
            db_path=None,  # не сохраняем в БД
            output_path=Path("data/output") / f"_validation_{spec_id}.xlsx",
        )
    except Exception as e:
        ui.notify(f"Ошибка: {e}", type="negative")
        return

    # Обновить таблицу ошибок
    if _error_table is not None:
        rows = _validation_errors_to_rows(result.validation_errors)
        _error_table.rows = rows
        _error_table.update()

    # Показать статус
    if _status_label is not None:
        _status_label.set_text(
            f"Готово: {len(result.validation_errors)} ошибок валидации"
        )
        _status_label.update()

    # Уведомление с итогом
    if result.validation_errors:
        critical = sum(
            1
            for e in result.validation_errors
            if _severity_value(e.severity) == "critical"
        )
        warnings = sum(
            1
            for e in result.validation_errors
            if _severity_value(e.severity) == "warning"
        )
        ui.notify(
            f"Валидация: {critical} критичных, {warnings} предупреждений",
            type="warning" if critical else "info",
        )
    else:
        ui.notify("Валидация пройдена: ошибок нет", type="positive")
