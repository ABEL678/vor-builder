"""Вкладка «Спецификации» для NiceGUI-приложения.

Отображает таблицу загруженных СО из БД с кнопками управления.

Этап: 2.2
"""

from datetime import datetime
from typing import Any

from nicegui import ui

from vor.db import Database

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
            }
        )
    return rows


# ============================================
# ДЕЙСТВИЯ
# ============================================


def _open_spec(spec_id: int) -> None:
    """Открыть спецификацию (placeholder — будет в 2.3).

    Args:
        spec_id: ID спецификации.
    """
    ui.notify(f"Открыть СО ID={spec_id} — будет в 2.3")


async def _delete_spec(spec_id: int) -> None:
    """Удалить спецификацию с подтверждением.

    Args:
        spec_id: ID спецификации.
    """
    with ui.dialog() as dialog, ui.card():
        ui.label(f"Удалить СО ID={spec_id}?")
        with ui.row():
            ui.button("Да", on_click=lambda: dialog.submit(True))
            ui.button("Отмена", on_click=lambda: dialog.submit(False))

    result = await dialog
    if result:
        with Database() as db:
            db.delete_specification(spec_id)
        _refresh_specs()
        ui.notify(f"СО ID={spec_id} удалена")


# ============================================
# ПУБЛИЧНЫЙ ИНТЕРФЕЙС
# ============================================


def create_specs_tab() -> None:
    """Создать элементы вкладки «Спецификации».

    Создаёт заголовок, панель кнопок и таблицу загруженных СО
    внутри текущего ui.tab_panel.

    Замечание: выбранная СО не сохраняется в state.
    Вкладка «Спецификации» — только просмотр/удаление списка.
    Выбор СО для работы происходит на вкладках «Генерация ВОР»
    и «Валидация».

    Кнопки «Загрузить из SharePoint» и «Загрузить из файла» —
    placeholder (реализация в этапе 3).
    """
    # Таблица (глобальная переменная для обновления)
    table: ui.table = ui.table(columns=[], rows=[])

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
