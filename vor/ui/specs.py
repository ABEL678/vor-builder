"""Вкладка «Спецификации» для NiceGUI-приложения.

Отображает таблицу загруженных СО из БД с кнопками управления.

Этап: 2.2
"""

import sqlite3
from datetime import datetime
from typing import Any

from nicegui import ui

from vor.db import Database
from vor.ui.state import save_selected_spec

# ============================================
# КОЛОНКИ ТАБЛИЦЫ
# ============================================

TABLE_COLUMNS: list[dict[str, Any]] = [
    {"name": "id", "label": "ID", "field": "id", "sortable": True},
    {"name": "spec_code", "label": "Шифр", "field": "spec_code", "sortable": True},
    {"name": "revision", "label": "Ревизия", "field": "revision"},
    {"name": "revision_date", "label": "Дата", "field": "revision_date"},
    {"name": "discipline", "label": "Дисциплина", "field": "discipline"},
    {"name": "position_count", "label": "Позиций", "field": "position_count"},
    {"name": "status", "label": "Статус", "field": "status"},
    {"name": "actions", "label": "Действия", "field": "actions", "align": "center"},
]


# ============================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================


def _format_date(value: Any) -> str:
    """Форматировать дату из БД в DD.MM.YYYY.

    Args:
        value: Значение даты из БД (строка или date).

    Returns:
        Отформатированная дата или пустая строка.
    """
    if not value:
        return ""
    try:
        dt = datetime.fromisoformat(str(value))
        return dt.strftime("%d.%m.%Y")
    except (ValueError, TypeError):
        return str(value)


def _specs_to_rows(specs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Преобразовать спецификации из БД в строки таблицы.

    Args:
        specs: Список спецификаций из db.list_specifications().

    Returns:
        Список словарей для ui.table.
    """
    rows: list[dict[str, Any]] = []
    for spec in specs:
        # Извлекаем количество позиций из parsed_data
        position_count = 0
        parsed = spec.get("parsed_data")
        if isinstance(parsed, dict):
            items = parsed.get("items", [])
            if isinstance(items, list):
                position_count = len(items)

        rows.append(
            {
                "id": spec["id"],
                "spec_code": spec["spec_code"],
                "revision": spec["revision"],
                "revision_date": _format_date(spec["revision_date"]),
                "discipline": spec["discipline"],
                "position_count": position_count,
                "status": spec["status"],
                "actions": "",
            }
        )
    return rows


# ============================================
# ДЕЙСТВИЯ
# ============================================


def _open_spec(spec_id: int) -> None:
    """Выбрать спецификацию для работы и перезагрузить страницу.

    Args:
        spec_id: ID спецификации.
    """
    save_selected_spec(spec_id)
    ui.navigate.reload()


async def _confirm_delete(
    spec_id: int,
    table: ui.table,
    dialog: ui.dialog,
    label: ui.label,
) -> None:
    """Удалить спецификацию после подтверждения.

    Args:
        spec_id: ID спецификации.
        table: Таблица спецификаций для обновления.
        dialog: Диалог подтверждения (создан один раз при построении вкладки).
        label: Текст вопроса в диалоге.
    """
    label.set_text(f"Удалить СО ID={spec_id}?")
    dialog.open()
    if not await dialog:
        return

    try:
        with Database() as db:
            db.delete_specification(spec_id)
    except sqlite3.IntegrityError:
        ui.notify("Нельзя удалить: есть связанные ВОР", type="warning")
        return

    _refresh_specs(table)
    ui.notify(f"СО ID={spec_id} удалена", type="info")


# ============================================
# ПУБЛИЧНЫЙ ИНТЕРФЕЙС
# ============================================


def create_specs_tab() -> None:
    """Создать элементы вкладки «Спецификации».

    Создаёт заголовок, панель кнопок, таблицу загруженных СО
    и кнопки действий в строках («Открыть СО», «Удалить СО»)
    внутри текущего ui.tab_panel.

    «Открыть СО» сохраняет выбор в state (selected_spec) и
    перезагружает страницу, чтобы select на вкладке «Генерация ВОР»
    подхватил значение. «Удалить СО» спрашивает подтверждение.

    Кнопки «Загрузить из SharePoint» и «Загрузить из файла» —
    placeholder (реализация в этапе 3).
    """
    # Таблица (глобальная переменная для обновления)
    table: ui.table = ui.table(columns=[], rows=[])

    # Диалог подтверждения (один раз, вне слота таблицы)
    with ui.dialog() as dialog, ui.card():
        label = ui.label()
        with ui.row():
            ui.button("Да", on_click=lambda: dialog.submit(True))
            ui.button("Отмена", on_click=lambda: dialog.submit(False))

    # Кнопки действий в строках таблицы (id строки приходит из JS)
    with table.add_slot("body-cell-actions"), table.cell("actions"):
        ui.button("Открыть СО").props("flat dense").on(
            "click",
            js_handler="() => emit(props.row.id)",
            handler=lambda e: _open_spec(int(e.args)),
        )
        ui.button("Удалить СО", color="negative").props("flat dense").on(
            "click",
            js_handler="() => emit(props.row.id)",
            handler=lambda e: _confirm_delete(int(e.args), table, dialog, label),
        )

    # Заголовок
    ui.label("Спецификации").classes("text-h5 mt-4")

    # Панель кнопок
    with ui.row():
        ui.button("Обновить", on_click=lambda: _refresh_specs(table))
        ui.button(
            "Загрузить из SharePoint",
            on_click=lambda: ui.notify("Не реализовано в 2.2"),
        )
        ui.button(
            "Загрузить из файла",
            on_click=lambda: ui.notify("Не реализовано в 2.2"),
        )

    # Загрузить данные
    _refresh_specs(table)


def _refresh_specs(table: ui.table) -> None:
    """Обновить таблицу спецификаций из БД.

    Args:
        table: Элемент ui.table для обновления.
    """
    with Database() as db:
        specs = db.list_specifications()

    rows = _specs_to_rows(specs)
    table.columns = TABLE_COLUMNS
    table.rows = rows
    table.update()
